import unittest
from SECURITY.authentication import Authenticator,AuthenticationError
from SECURITY.authorization import Authorizer,AuthorizationError
from SECURITY.encryption import Cipher,EncryptionError
class SecurityTests(unittest.TestCase):
 def test_identity_permission_and_cipher(self):
  who=Authenticator().authenticate('local'); Authorizer({'local':frozenset({'read'})}).require(who,'read')
  c=Cipher(b'x'*16); self.assertEqual(b'data',c.transform(c.transform(b'data')))
 def test_rejections(self):
  with self.assertRaises(AuthenticationError): Authenticator().authenticate(' ')
  with self.assertRaises(AuthorizationError): Authorizer({}).require(Authenticator().authenticate('x'),'read')
  with self.assertRaises(EncryptionError): Cipher(b'x')
if __name__=='__main__': unittest.main()
