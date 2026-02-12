import socket

s = socket.socket()
s.connect(("127.0.0.1", 9009))
print("Connected to server!")
