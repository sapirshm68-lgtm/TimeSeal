import socket

s = socket.socket()
s.bind(("127.0.0.1", 9009))
s.listen(1)
print("Server listening on 127.0.0.1:9009")
conn, addr = s.accept()
print("Client connected:", addr)
