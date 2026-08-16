from dataclasses import dataclass
class AuthenticationError(ValueError): pass
@dataclass(frozen=True, slots=True)
class Identity: subject: str
class Authenticator:
 def authenticate(self, subject: str) -> Identity:
  if type(subject) is not str or not subject or subject != subject.strip(): raise AuthenticationError("invalid subject")
  return Identity(subject)
