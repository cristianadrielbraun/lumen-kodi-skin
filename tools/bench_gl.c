/* Counts what Kodi asks of the graphics driver: tools/bench_local.py builds this and loads it into the test Kodi
 * (LD_PRELOAD), tools/bench_box.py reads the counters. Kodi's own System.FPS can't tell: it keeps its last value while
 * nothing is drawn.
 *
 * The file named by LUMEN_BENCH_GL holds struct counters (all of it 64-bit, little endian; bench_box.py class Gl):
 * frames drawn, draw calls, texture binds, bytes of pictures sent to the GPU, pixels drawn (every layer counts: divided by
 * the frames and the screen's pixels it is the overdraw), how often and how long (ns) Kodi's main thread slept to let a
 * script in, and for each of the last RING frames when it was drawn, the CPU time the drawing thread had used by then, and by
 * when the work for it began: after the frame before, or after the last rest.
 *
 * weak[] in the same file, which tools/weak.py writes at any moment, makes it a weak device: after each frame Kodi's main thread waits for as long as that device
 * would still be busy. weak[0]: how many thousandths longer its processor takes for the same work; [1]: how many million pixels its GPU paints in a
 * second, every layer counted; [2]: ns its driver needs for each draw call, besides; all 0: as it is. The GPU works on one frame while the processor is at the
 * next one, and a frame is shown at the next 60th of a second, as on a TV. So animations really lose frames, and can be filmed. The ring shown[]
 * holds when each frame was up.
 *
 * The work of a frame is told by its instructions (work[], of the main thread, outside the kernel), NS_PER_1000 each thousand: the CPU time of the same
 * frame doubles here when something else runs on this PC, and then the same skin gave 18 or 59 frames a second. Where they can't be counted it is the time. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <fcntl.h>
#include <linux/perf_event.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/syscall.h>
#include <time.h>
#include <unistd.h>

#define RING 16384
#define REST 40000000 /* ns Kodi's main thread sleeps after a turn in which nothing was drawn (RenderSystemGL.cpp) */
#define QUERIES 8
#define NS_PER_1000 128 /* what 1000 instructions of Home take on the PC all this was measured on, with nothing else running */
#define GL_SAMPLES_PASSED 0x8914
#define GL_QUERY_RESULT 0x8866

struct counters {
	uint64_t frames, draws, binds, upload, pixels, pixel_frames, holds, held;
	uint64_t at[RING], cpu[RING], start[RING]; /* of frame n (n % RING): CLOCK_MONOTONIC ns, the thread's CPU time in ns (both) */
	uint64_t painted[RING], calls[RING], shown[RING]; /* pixels, draw calls, CLOCK_MONOTONIC ns at which the weak device shows it (0: none) */
	uint64_t weak[3];
	uint64_t work[RING]; /* instructions of frame n (0: not counted) */
};

static struct counters *c;
static uint64_t begins; /* start[] of the next frame */
static void *(*get_proc)(const char *);
static void (*gen_queries)(int, unsigned *), (*begin_query)(unsigned, unsigned), (*end_query)(unsigned);
static void (*get_result)(unsigned, unsigned, uint64_t *);
static unsigned query[QUERIES];
static uint64_t begun;
static uint64_t work_begins;

static void setup(void) {
	static int done;
	if (done)
		return;
	done = 1;
	const char *path = getenv("LUMEN_BENCH_GL");
	int fd = path ? open(path, O_RDWR | O_CREAT, 0600) : -1;
	if (fd < 0 || ftruncate(fd, sizeof *c))
		return;
	void *m = mmap(NULL, sizeof *c, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
	close(fd);
	if (m != MAP_FAILED)
		c = m;
	*(void **)&get_proc = dlsym(RTLD_NEXT, "eglGetProcAddress");
	if (!get_proc)
		*(void **)&get_proc = dlsym(RTLD_NEXT, "glXGetProcAddressARB");
}

static uint64_t now(clockid_t clock) {
	struct timespec t;
	clock_gettime(clock, &t);
	return (uint64_t)t.tv_sec * 1000000000u + (uint64_t)t.tv_nsec;
}

/* Instructions of the calling thread so far, outside the kernel; 0: this system doesn't tell. Only the main thread draws */
static uint64_t instructions(void) {
	static int fd = -2;
	uint64_t n = 0;
	if (fd == -2) {
		struct perf_event_attr a = {.type = PERF_TYPE_HARDWARE, .size = sizeof a, .config = PERF_COUNT_HW_INSTRUCTIONS, .exclude_kernel = 1, .exclude_hv = 1};
		fd = (int)syscall(SYS_perf_event_open, &a, 0, -1, -1, PERF_FLAG_FD_CLOEXEC);
	}
	return fd >= 0 && read(fd, &n, sizeof n) == sizeof n ? n : 0;
}

/* GL_SAMPLES_PASSED from one swap to the next. at_once: of the frame that ends here, as the weak device has to know it (this GPU
 * has it in no time); else of the one QUERIES - 2 frames before, when it is long there */
static uint64_t count_pixels(int at_once) {
	uint64_t n = 0;
	if (!get_proc)
		return 0;
	if (!gen_queries) {
		*(void **)&gen_queries = get_proc("glGenQueries");
		*(void **)&begin_query = get_proc("glBeginQuery");
		*(void **)&end_query = get_proc("glEndQuery");
		*(void **)&get_result = get_proc("glGetQueryObjectui64v");
		if (!gen_queries || !begin_query || !end_query || !get_result) {
			get_proc = NULL;
			return 0;
		}
		gen_queries(QUERIES, query);
	}
	if (begun)
		end_query(GL_SAMPLES_PASSED);
	uint64_t back = at_once ? 0 : QUERIES - 2;
	if (begun > back) {
		get_result(query[(begun - back) % QUERIES], GL_QUERY_RESULT, &n);
		c->pixels += n;
		c->pixel_frames++;
		if (c->frames >= back)
			c->painted[(c->frames - back) % RING] = n;
	}
	begun++;
	begin_query(GL_SAMPLES_PASSED, query[begun % QUERIES]);
	return n;
}

/* Wait for what the weak device would still have to do for frame n. worked: ns it takes here; t: when that was done */
static void wait_for_it(uint64_t n, uint64_t worked, uint64_t t, uint64_t pixels) {
	static uint64_t cpu_done, gpu_done, last;
	const uint64_t field = 1000000000u / 60;
	/* begun when the one before was handed over or, after a rest, as long ago as it took here */
	uint64_t began = t - worked > cpu_done + 2 * field ? t - worked : cpu_done;
	cpu_done = began + worked * c->weak[0] / 1000 + c->calls[n % RING] * c->weak[2];
	if (cpu_done < t)
		cpu_done = t;
	if (cpu_done < gpu_done) /* one frame waits for the GPU, not more */
		cpu_done = gpu_done;
	gpu_done = cpu_done + (c->weak[1] ? pixels * 1000 / c->weak[1] : 0);
	uint64_t shown = (gpu_done / field + 1) * field;
	if (shown <= last) /* one in a field */
		shown = last + field;
	c->shown[n % RING] = last = shown;
	struct timespec until = {(time_t)(cpu_done / 1000000000u), (long)(cpu_done % 1000000000u)};
	while (clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &until, NULL))
		;
}

static void frame(void) {
	static uint64_t draws;
	setup();
	if (!c)
		return;
	uint64_t n = c->frames, used = now(CLOCK_THREAD_CPUTIME_ID), t = now(CLOCK_MONOTONIC);
	uint64_t all = instructions(), work = all && work_begins ? all - work_begins : 0;
	c->work[n % RING] = work;
	c->calls[n % RING] = c->draws - draws;
	draws = c->draws;
	c->shown[n % RING] = 0;
	uint64_t pixels = count_pixels(c->weak[0] > 0);
	if (c->weak[0])
		wait_for_it(n, work ? work * NS_PER_1000 / 1000 : used - begins, t, pixels);
	c->at[n % RING] = now(CLOCK_MONOTONIC);
	c->start[n % RING] = begins;
	c->cpu[n % RING] = used;
	begins = now(CLOCK_THREAD_CPUTIME_ID);
	work_begins = instructions();
	__atomic_thread_fence(__ATOMIC_RELEASE);
	c->frames++;
}

#define REAL(name) \
	static typeof(name) *real; \
	if (!real) \
		*(void **)&real = dlsym(RTLD_NEXT, #name)

/* CApplication::FrameMove: a script's call that needs the screen (xbmc.getCondVisibility, a change to a list item) is let in
 * between two frames, and the main thread sleeps 2 to 80 ms meanwhile */
int nanosleep(const struct timespec *wanted, struct timespec *left) {
	REAL(nanosleep);
	if (!c || !wanted || gettid() != getpid())
		return real(wanted, left);
	if (wanted->tv_sec == 0 && wanted->tv_nsec == REST) {
		int result = real(wanted, left);
		begins = now(CLOCK_THREAD_CPUTIME_ID);
		work_begins = instructions();
		return result;
	}
	c->holds++;
	c->held += (uint64_t)wanted->tv_sec * 1000000000u + (uint64_t)wanted->tv_nsec;
	return real(wanted, left);
}

unsigned eglSwapBuffers(void *display, void *surface) {
	REAL(eglSwapBuffers);
	frame();
	return real(display, surface);
}

void glXSwapBuffers(void *display, unsigned long drawable) {
	REAL(glXSwapBuffers);
	frame();
	real(display, drawable);
}

void glDrawElements(unsigned mode, int count, unsigned type, const void *indices) {
	REAL(glDrawElements);
	if (c)
		c->draws++;
	real(mode, count, type, indices);
}

void glDrawArrays(unsigned mode, int first, int count) {
	REAL(glDrawArrays);
	if (c)
		c->draws++;
	real(mode, first, count);
}

void glBindTexture(unsigned target, unsigned texture) {
	REAL(glBindTexture);
	if (c)
		c->binds++;
	real(target, texture);
}

static uint64_t bytes(int w, int h, unsigned format) {
	int px = format == 0x1903 || format == 0x1906 || format == 0x1909 ? 1 : format == 0x8227 ? 2 : format == 0x1907 ? 3 : 4;
	return (uint64_t)w * (uint64_t)h * (uint64_t)px;
}

void glTexImage2D(unsigned target, int level, int internal, int w, int h, int border, unsigned format, unsigned type, const void *data) {
	REAL(glTexImage2D);
	setup();
	if (c && data)
		c->upload += bytes(w, h, format);
	real(target, level, internal, w, h, border, format, type, data);
}

void glTexSubImage2D(unsigned target, int level, int x, int y, int w, int h, unsigned format, unsigned type, const void *data) {
	REAL(glTexSubImage2D);
	if (c)
		c->upload += bytes(w, h, format);
	real(target, level, x, y, w, h, format, type, data);
}
