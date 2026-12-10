"""Built-in converters. To add a new one, create a module here that registers a
`Converter` subclass with `@register`, and add its name to BUILTIN."""

BUILTIN = [
    "images",
    "pdf_images",
    "documents",
    "spreadsheets",
    "slides",
]
