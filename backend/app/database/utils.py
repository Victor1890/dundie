import importlib
import pkgutil

# def import_all_models():
#     """Recorre todos los módulos dentro de app.database.models y los importa.
#     """
#     for loader, module_name, is_pkg in pkgutil.walk_packages(
#         models.__path__,
#         models.__name__ + "."
#     ):
#         if module_name.endswith(".base"):
#             continue
#         importlib.import_module(module_name)


def import_all_models(package_name: str = "app.db.models"):
    """
    Importa todos los módulos dentro de package_name para asegurar que
    todas las relaciones SQLAlchemy estén resueltas.
    """
    import importlib.util

    spec = importlib.util.find_spec(package_name)
    if spec is None or not spec.submodule_search_locations:
        raise ImportError(
            f"Package '{package_name}' not found or has no submodule locations"
        )

    for _, modname, _ in pkgutil.walk_packages(
        spec.submodule_search_locations,
        prefix=package_name + ".",
    ):
        # Import all modules in the models package (skip __init__ and base_models)
        if not modname.endswith("__init__") and not modname.endswith("base_models"):
            importlib.import_module(modname)
