"""Run ON the box: python3 - method '{"params":...}'  -> Kodi JSON-RPC with the webserver creds from guisettings."""
import base64, json, re, sys, urllib.request
g = open('/storage/.kodi/userdata/guisettings.xml').read()
val = lambda k, d='': (re.search(r'id="%s"[^>]*>([^<]*)' % k, g) or [None, d])[1]
auth = base64.b64encode(('%s:%s' % (val('services.webserverusername', 'kodi'), val('services.webserverpassword'))).encode()).decode()
body = json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': sys.argv[1], 'params': json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}}).encode()
req = urllib.request.Request('http://127.0.0.1:8080/jsonrpc', body, {'Content-Type': 'application/json', 'Authorization': 'Basic ' + auth})
print(json.dumps(json.load(urllib.request.urlopen(req, timeout=120)), indent=1)[:4000])
