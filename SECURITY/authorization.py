from .authentication import Identity
class AuthorizationError(PermissionError): pass
class Authorizer:
 def __init__(self, grants: dict[str,frozenset[str]]): self._grants={k:frozenset(v) for k,v in grants.items()}
 def require(self, identity: Identity, permission: str) -> None:
  if not isinstance(identity,Identity) or type(permission) is not str or permission not in self._grants.get(identity.subject,frozenset()): raise AuthorizationError("permission denied")
