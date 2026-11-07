"""Resolve screenshot references from the owning main node, never arbitrary file paths."""
import base64


def references(records, kind, output):
    for record in records[:3]:
        images = record.get('images', [])
        count = images if isinstance(images, int) else len(images)
        for index in range(min(count, 4)):
            if len(output) >= 8:
                return
            output.append({'kind': kind, 'id': record['id'], 'index': index})


def resolve(references):
    from . import canvas, teach_store
    parts, total = [], 0
    for ref in references:
        found = (canvas.store.marks_image(ref.id, ref.index) if ref.kind == 'marks'
                 else teach_store.image(ref.id, ref.index))
        if found is None:
            raise ValueError('A referenced screenshot is no longer available; point or record it again')
        data, media = found
        total += len(data)
        if len(data) > 8 * 1024 * 1024 or total > 24 * 1024 * 1024:
            raise ValueError('Screenshots exceed the image input size limit')
        parts.append({'type': 'image_url', 'image_url': {
            'url': 'data:' + media + ';base64,' + base64.b64encode(data).decode('ascii')}})
    return parts


def resolve_inline(images):
    """Bounded image payloads from terminal frontends; no client filesystem paths."""
    import binascii
    parts, total = [], 0
    signatures = {"image/png": lambda b: b.startswith(b"\x89PNG\r\n\x1a\n"),
                  "image/jpeg": lambda b: b.startswith(b"\xff\xd8\xff"),
                  "image/gif": lambda b: b.startswith((b"GIF87a", b"GIF89a")),
                  "image/webp": lambda b: b.startswith(b"RIFF") and b[8:12] == b"WEBP"}
    for image in images:
        try:
            data = base64.b64decode(image.data, validate=True)
        except (ValueError, binascii.Error) as exc:
            raise ValueError("Invalid terminal image encoding") from exc
        total += len(data)
        if len(data) > 8 * 1024 * 1024 or total > 24 * 1024 * 1024:
            raise ValueError("Terminal images exceed the image input size limit")
        if image.mimeType not in signatures or not signatures[image.mimeType](data):
            raise ValueError("Terminal image does not match its media type")
        parts.append({"type": "image_url", "image_url": {
            "url": "data:" + image.mimeType + ";base64," + image.data}})
    return parts
