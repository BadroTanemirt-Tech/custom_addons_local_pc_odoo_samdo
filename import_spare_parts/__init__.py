from . import models

def _import_master_names_hook(env):
    from .data.import_hook import import_master_names
    import_master_names(env)