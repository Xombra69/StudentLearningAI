"""Small helpers for finding things on a page."""


def button(app, label):
    return next(b for b in app.button if b.label == label)


def named(app, kind, key):
    return next(w for w in getattr(app, kind) if w.key == key)


def labelled(app, kind, label):
    return next(w for w in getattr(app, kind) if w.label == label)


def click(app, widget):
    widget.click()
    app.run()
    assert not app.exception


def values(elements):
    return [e.value for e in elements]


def on_page(app, text):
    return any(text in m.value for m in app.markdown)
