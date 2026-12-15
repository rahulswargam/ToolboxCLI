from dataclasses import dataclass
from toolboxcli.data.catalog import CATALOG


@dataclass(frozen=True)
class DesktopTool:
    key: str
    label: str
    description: str
    category: str
    icon: str


ICONS = {"compress_images": "image", "images_to_pdf": "image", "rename_by_date": "folder",
         "pdf_to_jpg": "image", "pdf_to_word": "file", "unlock_pdf": "lock",
         "lock_pdf": "lock", "resize_pdf": "compress", "find_duplicates": "copy"}
# Desktop names that differ from the terminal app's catalog.
NAMES = {"resize_pdf": "Compress PDF", "rename_by_date": "Rename Image File Names",
         "find_duplicates": "Find Duplicates"}
# Short, plain descriptions for the dashboard cards and tool windows.
DESCRIPTIONS = {
    "compress_images": "Shrink images to a size you choose.",
    "images_to_pdf": "Turn images into one PDF or several.",
    "rename_by_date": "Rename photos in the order they were taken.",
    "pdf_to_jpg": "Save each PDF page as a JPG image.",
    "pdf_to_word": "Turn a PDF into an editable Word file.",
    "unlock_pdf": "Remove the password from a PDF you can open.",
    "lock_pdf": "Protect a PDF with a password.",
    "resize_pdf": "Shrink a PDF to a size you choose.",
    "find_duplicates": "List duplicate files in a folder.",
    "fill_pdf": "Type into PDF forms and sign them.",
    "merge_pdf": "Combine PDFs in the order you want.",
    "sign_pdf": "Add your signature to a PDF.",
    "rotate_pdf": "Turn PDF pages the right way round.",
    "organize_pdf": "Drag pages into a new order.",
    "remove_pages": "Delete the pages you don't need.",
    "remove_duplicates": "Move duplicate copies to the Recycle Bin.",
}
TOOLS = [DesktopTool(t.key, NAMES.get(t.key, t.label), DESCRIPTIONS[t.key], c.name, ICONS[t.key])
         for c in CATALOG for t in c.tools]
TOOLS += [
    DesktopTool("fill_pdf", "Fill PDF Forms", DESCRIPTIONS["fill_pdf"], "PDF Tools", "pen"),
    DesktopTool("merge_pdf", "Merge PDF", DESCRIPTIONS["merge_pdf"], "PDF Tools", "merge"),
    DesktopTool("sign_pdf", "Sign PDF", DESCRIPTIONS["sign_pdf"], "PDF Tools", "pen"),
    DesktopTool("rotate_pdf", "Rotate PDF", DESCRIPTIONS["rotate_pdf"], "PDF Tools", "rotate"),
    DesktopTool("organize_pdf", "Organize PDF", DESCRIPTIONS["organize_pdf"], "PDF Tools", "grid"),
    DesktopTool("remove_pages", "Remove Pages", DESCRIPTIONS["remove_pages"], "PDF Tools", "remove"),
    DesktopTool("remove_duplicates", "Remove Duplicate Files", DESCRIPTIONS["remove_duplicates"], "File Management", "copy"),
]


def action_label(key, count=1):
    """The run button names the job: "Compress Image" for one file, "Compress Images" for several."""
    many = count != 1
    labels = {
        "compress_images": "Compress Images" if many else "Compress Image",
        "images_to_pdf": "Convert Images to PDF" if many else "Convert Image to PDF",
        "rename_by_date": "Rename Images by Date",
        "pdf_to_jpg": "Convert PDF to JPG",
        "pdf_to_word": "Convert PDF to Word",
        "unlock_pdf": "Unlock PDF",
        "lock_pdf": "Lock PDF",
        "resize_pdf": "Compress PDF",
        "find_duplicates": "Find Duplicates",
        "merge_pdf": f"Merge {count} PDFs" if count > 1 else "Merge PDFs",
        "rotate_pdf": "Rotate & Save PDF",
        "organize_pdf": "Save New Page Order",
        "remove_pages": "Remove Selected Pages",
        "sign_pdf": "Sign & Save PDF",
        "fill_pdf": "Save Filled PDF",
    }
    return labels.get(key, "Run Tool")


def running_label(key, count=1):
    many = count != 1
    labels = {
        "compress_images": f"Compressing {count} Images" if many else "Compressing Your Image",
        "images_to_pdf": f"Converting {count} Images" if many else "Converting Your Image",
        "rename_by_date": "Renaming Your Images",
        "pdf_to_jpg": "Rendering Pages to JPG",
        "pdf_to_word": "Converting to Word",
        "unlock_pdf": "Unlocking Your PDF",
        "lock_pdf": "Locking Your PDF",
        "resize_pdf": "Compressing Your PDF",
        "find_duplicates": "Scanning for Duplicates",
    }
    return labels.get(key, "Working on It")
