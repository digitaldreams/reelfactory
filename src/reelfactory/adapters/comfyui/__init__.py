"""ComfyUI as a painter and a picture changer: the engine starts the program itself and stops it."""

from reelfactory.adapters.comfyui.image_generator import ComfyUiImageGenerator
from reelfactory.adapters.comfyui.picture_changer import ComfyUiPictureChanger

__all__ = ["ComfyUiImageGenerator", "ComfyUiPictureChanger"]
