"""PgUp, PgDn, Home and End on the long lists, from one place. [designed: T402, #1228]

Two kinds of list, as in the original:
- `turn_page`: a list drawn a fixed page at a time (S04 and S07's countries, S08's pool). [confirmed: opengoal2 98663526,
  src/pascal/manage.pas, `country_list_screen` 1771:25EA ff.] PgUp and PgDn keep the row and change the page, where there is one; Home is the
  first item and End the last.
- `scroll`: a window that slides over the list (S11's fixtures and its opponents). [confirmed: opengoal2 98663526, utility.pas, `scroll_list`]
  PgDn moves the window by a page with the same row; with less than a page left it stops at the end, and at the end it goes to the last item.
  PgUp is its mirror.
"""
from PySide6.QtCore import Qt

PAGE_KEYS = (Qt.Key.Key_PageUp, Qt.Key.Key_PageDown, Qt.Key.Key_Home, Qt.Key.Key_End)


def bind_page_keys(screen, jump):
    """The four keys call `jump(key)`. They are not on the key line: ↑↓ stand there for the list, as on the original's screens."""
    for key in PAGE_KEYS:
        screen.bind((key,), "", lambda key=key: jump(key), shown=False)


def turn_page(index, page, count, key):
    """The item after `key` in a list of `count` items drawn `page` at a time."""
    if key == Qt.Key.Key_Home or not count:
        return 0
    if key == Qt.Key.Key_End:
        return count - 1
    if key == Qt.Key.Key_PageUp:
        return index - page if index >= page else index
    last = (count - 1) // page
    return min(index + page, count - 1) if index // page < last else index


def scroll(index, top, page, count, key):
    """(item, first item shown) after `key` in a list of `count` items seen through a window of `page` rows."""
    if key == Qt.Key.Key_Home or not count:
        return 0, 0
    end = max(0, count - page)
    if key == Qt.Key.Key_End:
        return count - 1, end
    row = index - top
    if key == Qt.Key.Key_PageUp:
        if top == 0:
            return 0, 0
        top = max(0, top - page)
    else:
        if top >= end:
            return count - 1, top
        top = min(end, top + page)
    return top + row, top
