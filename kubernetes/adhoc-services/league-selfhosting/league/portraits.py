from io import BytesIO

from django import forms
from PIL import Image, ImageOps


class PortraitField(forms.FileField):
    def clean(self, data, initial=None):
        upload = super().clean(data, initial)
        if not upload:
            return None
        if upload.size > 5 * 1024 * 1024:
            raise forms.ValidationError("Elige una imagen de hasta 5 MB.")
        try:
            with Image.open(upload, formats=["JPEG", "PNG", "WEBP"]) as image:
                if image.width * image.height > 20000000:
                    raise forms.ValidationError("Elige una imagen de hasta 20 megapíxeles.")
                image.thumbnail((600, 600))
                portrait = ImageOps.pad(ImageOps.exif_transpose(image).convert("RGB"),
                                        (160, 160), color="#101719")
                output = BytesIO()
                portrait.save(output, "JPEG", quality=88)
                return output.getvalue()
        except (OSError, ValueError, Image.DecompressionBombError) as error:
            raise forms.ValidationError("Elige una foto JPG, PNG o WebP válida.") from error
