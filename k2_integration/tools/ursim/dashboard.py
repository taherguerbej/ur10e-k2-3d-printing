import socket,sys,time
s=socket.create_connection(('127.0.0.1',29999),5); f=s.makefile('rw'); print(f.readline().strip())
for c in sys.argv[1:]:
    if c.startswith('sleep'): time.sleep(float(c[5:])); continue
    f.write(c+'\n'); f.flush(); print(c,'->',f.readline().strip())
