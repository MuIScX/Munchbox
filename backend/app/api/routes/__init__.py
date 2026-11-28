from fastapi import FastAPI
from app.api.routes.auth       import router as auth_router
from app.api.routes.staff      import router as staff_router
from app.api.routes.ingredient import router as ingredient_router
from app.api.routes.menu       import menu_router, recipe_router
from app.api.routes.sale       import router as sale_router
from app.api.routes.report     import router as report_router
from app.api.routes.predict    import router as predict_router
from app.api.routes.munchbox   import router as munchbox_router
from app.api.routes.restaurant import router as restaurant_router
from app.api.routes.data_import import router as import_router


def register_routes(app: FastAPI):
    app.include_router(auth_router)
    app.include_router(staff_router)
    app.include_router(ingredient_router)
    app.include_router(menu_router)
    app.include_router(recipe_router)
    app.include_router(sale_router)
    app.include_router(report_router)
    app.include_router(predict_router)
    app.include_router(munchbox_router)
    app.include_router(restaurant_router)
    app.include_router(import_router)
