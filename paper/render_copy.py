"""Optional fixed-image PDF for readers that cannot display embedded CJK fonts."""
from pathlib import Path
import fitz

def main():
    base=Path(__file__).resolve().parent / "build"
    with fitz.open(base / "GingerGrid-zh.pdf") as source, fitz.open() as out:
        for page in source:
            pix=page.get_pixmap(dpi=216,alpha=False)
            dst=out.new_page(width=page.rect.width,height=page.rect.height)
            dst.insert_image(dst.rect,stream=pix.tobytes("png"))
        out.set_metadata({"title":"面向姜岛农场的洒水器最优布局（图像版）"})
        out.save(base/"GingerGrid-zh-compatible.pdf",garbage=4,deflate=True)

if __name__=="__main__":
    main()
