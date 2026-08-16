import hashlib
class EncryptionError(ValueError): pass
class Cipher:
 def __init__(self,key: bytes):
  if not isinstance(key,bytes) or len(key)<16: raise EncryptionError("invalid key")
  self._key=key
 def _stream(self,n):
  return (hashlib.sha256(self._key+i.to_bytes(8,'big')).digest() for i in range((n+31)//32))
 def transform(self,data: bytes) -> bytes:
  if not isinstance(data,bytes): raise EncryptionError("data must be bytes")
  stream=b''.join(self._stream(len(data))); return bytes(a^b for a,b in zip(data,stream))
