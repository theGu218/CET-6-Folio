"""生成「纸 · 墨 · 荧光笔」风格的 CET-6 Folio 应用图标（4x 超采样抗锯齿）。"""
from PIL import Image, ImageDraw, ImageFont

S = 4
im = Image.new("RGBA", (256 * S, 256 * S), (0, 0, 0, 0))
d = ImageDraw.Draw(im)
# 墨黑圆角底块（与界面左上角品牌标记保持一致）
d.rounded_rectangle((12 * S, 12 * S, 244 * S, 244 * S), radius=54 * S, fill="#1D1C1A")
# Georgia 斜体暖白数字 6
font = ImageFont.truetype(r"C:\Windows\Fonts\georgiai.ttf", 164 * S)
d.text((126 * S, 118 * S), "6", font=font, fill="#FFFEFB", anchor="mm")
# 底部荧光黄下划线
d.rounded_rectangle((74 * S, 198 * S, 182 * S, 214 * S), radius=8 * S, fill="#F7DA7A")
final = im.resize((256, 256), Image.Resampling.LANCZOS)
final.save("CET6Folio.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
