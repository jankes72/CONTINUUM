class MigrationError(RuntimeError): pass
class Migration:
 def apply(self, proposal): raise MigrationError('automatic migration is disabled')
