"""Independent of any particular avatar or animation. Metres, seconds, Z up."""
__all__=['Wardrobe','Outfit','spin_from_basis','local_vector','world_sources','Crowd','View','CameraQueue']
def __getattr__(name):
    if name in ('CameraQueue','View'):
        from . import camera
        return getattr(camera,name)
    if name=='Crowd':
        from .crowd import Crowd
        return Crowd
    if name not in __all__:raise AttributeError(name)
    from . import live
    return getattr(live,name)
