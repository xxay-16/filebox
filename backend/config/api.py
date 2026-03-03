from ninja import NinjaAPI

from files.api import router as files_router

api = NinjaAPI(title="FileBox API")
api.add_router("/files", files_router)
