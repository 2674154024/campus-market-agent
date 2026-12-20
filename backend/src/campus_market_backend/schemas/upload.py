from pydantic import BaseModel


class UploadResult(BaseModel):
    url: str
    width: int
    height: int
