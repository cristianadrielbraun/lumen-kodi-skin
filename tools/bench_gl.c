/* Counts what Kodi asks of the graphics driver: tools/bench_local.py builds this and loads it into the test Kodi
 * (LD_PRELOAD), tools/bench_box.py reads the counters. Kodi's own System.FPS can't tell: it keeps its last value while
 * nothing is drawn.
 *
 * The file named by LUMEN_BENCH_GL holds struct counters (all of it 64-bit, little endian; bench_box.py class Gl):
 * frames drawn, draw calls, texture binds, bytes of pictures sent to the GPU, pixels drawn (every layer counts: divided by
 * the frames and the screen's pixels it is the overdraw), how often and how long (ns) Kodi's main thread slept to let a
 * script in, and for each of the last RING frames when it was drawn, the CPU time the drawing thread had used by then, and by
 * when the work for it began: after the frame before, or after the last rest. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>

#define RING 16384
#define REST 40000000 /* ns Kodi's main thread sleeps after a turn in which nothing was drawn (RenderSystemGL.cpp) */
#define QUERIES 8
#define GL_SAMPLES_PASSED 0x8914
#define GL_QUERY_RESULT 0x8866

struct counters {
	uint64_t frames, draws, binds, upload, pixels, pixel_frames, holds, held;
	uint64_t at[RING], cpu[RING], start[RING]; /* of frame n (n % RING): CLOCK_MONOTONIC ns, the thread's CPU time in ns (both) */
};

static struct counters *c;
static uint64_t begins; /* start[] of the next frame */
static void *(*get_proc)(const char *);
static void (*gen_queries)(int, unsigned *), (*begin_query)(unsigned, unsigned), (*end_query)(unsigned);
static void (*get_result)(unsigned, unsigned, uint64_t *);
static unsigned query[QUERIES];
static uint64_t begun;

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
}

static uint64_t now(clockid_t clock) {
	struct timespec t;
	clock_gettime(clock, &t);
	return (uint64_t)t.tv_sec * 1000000000u + (uint64_t)t.tv_nsec;
}

/* GL_SAMPLES_PASSED from one swap to the next; a result is read QUERIES - 1 frames later, when it is long there */
static void count_pixels(void) {
	if (!get_proc)
		return;
	if (!gen_queries) {
		*(void **)&gen_queries = get_proc("glGenQueries");
		*(void **)&begin_query = get_proc("glBeginQuery");
		*(void **)&end_query = get_proc("glEndQuery");
		*(void **)&get_result = get_proc("glGetQueryObjectui64v");
		if (!gen_queries || !begin_query || !end_query || !get_result) {
			get_proc = NULL;
			return;
		}
		gen_queries(QUERIES, query);
	}
	if (begun)
		end_query(GL_SAMPLES_PASSED);
	if (begun >= QUERIES - 1) {
		uint64_t n = 0;
		get_result(query[(begun + 1) % QUERIES], GL_QUERY_RESULT, &n);
		c->pixels += n;
		c->pixel_frames++;
	}
	begun++;
	begin_query(GL_SAMPLES_PASSED, query[begun % QUERIES]);
}

static void frame(void) {
	setup();
	if (!c)
		return;
	count_pixels();
	c->at[c->frames % RING] = now(CLOCK_MONOTONIC);
	c->start[c->frames % RING] = begins;
	begins = c->cpu[c->frames % RING] = now(CLOCK_THREAD_CPUTIME_ID);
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
