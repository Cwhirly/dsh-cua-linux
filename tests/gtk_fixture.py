#!/usr/bin/env python3
"""A small GTK3 window used by the AT-SPI and input smoke test."""

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402


class Fixture:
    def __init__(self):
        self.window = Gtk.Window(title="CUA Linux Test")
        self.window.set_default_size(420, 260)
        self.window.connect("destroy", Gtk.main_quit)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.set_border_width(16)

        self.status = Gtk.Label(label="Status: ready")
        self.status.set_xalign(0)
        box.add(self.status)

        self.button = Gtk.Button(label="Press me")
        self.button.connect("clicked", self.on_press)
        box.add(self.button)

        self.entry = Gtk.Entry()
        self.entry.set_placeholder_text("type here")
        self.entry.connect("changed", self.on_changed)
        box.add(self.entry)

        self.check = Gtk.CheckButton(label="Enable option")
        self.check.connect("toggled", self.on_check)
        box.add(self.check)

        self.window.add(box)
        self.button.show()
        self.entry.show()
        self.check.show()
        self.window.show_all()

    def on_press(self, _button):
        self.status.set_text("Status: pressed")

    def on_changed(self, entry):
        self.status.set_text(f"Entry: {entry.get_text()}")

    def on_check(self, check):
        self.status.set_text("Check: on" if check.get_active() else "Status: ready")


if __name__ == "__main__":
    Fixture()
    Gtk.main()
