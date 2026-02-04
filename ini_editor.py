

import tkinter as tk
from tkinter import filedialog, messagebox
from configparser import ConfigParser

HOUSE_CODES = {
    "Atreides (A)": "A",
    "Harkonnen (H)": "H",
    "Ordos (O)": "O",
    "Fremen (F)": "F",
    "Sardaukar (S)": "S",
    "Mercenary (M)": "M",
    "Corrino (C)": "C",
}

class IniEditor:
    def __init__(self, root):
        self.root = root
        self.root.title("INI File Editor with House Overrides")

        self.parser = ConfigParser()
        self.current_file = None

        # Top controls
        tk.Button(root, text="Open INI File", command=self.load_file).pack(pady=5)

        self.section_var = tk.StringVar()
        self.section_menu = tk.OptionMenu(root, self.section_var, ())
        self.section_menu.pack(pady=5)

        # Scrollable frame for fields
        container = tk.Frame(root)
        container.pack(fill="both", expand=True)

        canvas = tk.Canvas(container)
        scrollbar = tk.Scrollbar(container, orient="vertical", command=canvas.yview)
        self.fields_frame = tk.Frame(canvas)

        self.fields_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )

        canvas.create_window((0, 0), window=self.fields_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # Save buttons
        tk.Button(root, text="Save", command=self.save).pack(pady=5)
        tk.Button(root, text="Save As...", command=self.save_as).pack(pady=5)

        # Data structures
        self.attribute_widgets = {} # base_key -> dict with default + overrides

    def load_file(self):
        path = filedialog.askopenfilename(filetypes=[("INI files", "*.ini"), ("All files", "*.*")])
        if not path:
            return

        self.current_file = path
        self.parser = ConfigParser()
        self.parser.read(path)

        # Update section dropdown
        menu = self.section_menu["menu"]
        menu.delete(0, "end")

        sections = self.parser.sections()
        if not sections:
            messagebox.showerror("Error", "No sections found in this INI file.")
            return

        for section in sections:
            menu.add_command(label=section, command=lambda s=section: self.load_section(s))

        first = sections[0]
        self.section_var.set(first)
        self.load_section(first)

    def load_section(self, section):
        self.section_var.set(section)

        # Clear old fields
        for widget in self.fields_frame.winfo_children():
            widget.destroy()
        self.attribute_widgets.clear()

        # Group keys into base + house overrides
        raw_items = dict(self.parser.items(section))
        grouped = {} # base_key -> {"default": value or None, "overrides": {house_code: value}}

        for key, value in raw_items.items():
            if "[" in key and key.endswith("]"):
                base, bracket = key.split("[", 1)
                house_code = bracket[:-1] # strip ]
                base = base.strip()
                grouped.setdefault(base, {"default": None, "overrides": {}})
                grouped[base]["overrides"][house_code] = value
            else:
                base = key.strip()
                grouped.setdefault(base, {"default": None, "overrides": {}})
                grouped[base]["default"] = value

        # Build UI rows
        row = 0
        for base_key, data in grouped.items():
            # Default label + entry
            tk.Label(self.fields_frame, text=base_key).grid(row=row, column=0, sticky="w", padx=5, pady=2)
            default_entry = tk.Entry(self.fields_frame, width=25)
            if data["default"] is not None:
                default_entry.insert(0, data["default"])
            default_entry.grid(row=row, column=1, padx=5, pady=2, sticky="w")

            # House override dropdown
            house_var = tk.StringVar()
            house_var.set("Add override for…")
            house_menu = tk.OptionMenu(
                self.fields_frame,
                house_var,
                "Add override for…",
                *HOUSE_CODES.keys(),
                command=lambda choice, bk=base_key: self.add_house_override(bk, choice)
            )
            house_menu.grid(row=row, column=2, padx=5, pady=2, sticky="w")

            # Container frame for overrides
            overrides_frame = tk.Frame(self.fields_frame)
            overrides_frame.grid(row=row + 1, column=0, columnspan=3, sticky="w", padx=25)

            self.attribute_widgets[base_key] = {
                "default": default_entry,
                "overrides_frame": overrides_frame,
                "overrides": {} # house_code -> (label_widget, entry_widget, remove_button)
            }

            # Existing overrides
            for house_code, value in data["overrides"].items():
                self._create_override_row(base_key, house_code, value)

            row += 2

    def _create_override_row(self, base_key, house_code, value):
        info = self.attribute_widgets[base_key]
        frame = info["overrides_frame"]

        row = len(info["overrides"])
        label = tk.Label(frame, text=f"{base_key} [{house_code}]")
        label.grid(row=row, column=0, sticky="w")

        entry = tk.Entry(frame, width=20)
        entry.insert(0, value)
        entry.grid(row=row, column=1, padx=5, pady=1)

        remove_btn = tk.Button(frame, text="X", command=lambda bk=base_key, hc=house_code: self.remove_override(bk, hc))
        remove_btn.grid(row=row, column=2, padx=5)

        info["overrides"][house_code] = (label, entry, remove_btn)

    def add_house_override(self, base_key, choice):
        if choice == "Add override for…":
            return
        house_code = HOUSE_CODES[choice]
        info = self.attribute_widgets[base_key]

        if house_code in info["overrides"]:
            messagebox.showinfo("Already exists", f"{base_key}[{house_code}] already has an override.")
            return

        # Default to current default value if present
        default_val = info["default"].get()
        self._create_override_row(base_key, house_code, default_val)

    def remove_override(self, base_key, house_code):
        info = self.attribute_widgets[base_key]
        label, entry, btn = info["overrides"][house_code]
        label.destroy()
        entry.destroy()
        btn.destroy()
        del info["overrides"][house_code]

    def save(self):
        if not self.current_file:
            return self.save_as()
        self._write_back()
        with open(self.current_file, "w") as f:
            self.parser.write(f)
        messagebox.showinfo("Saved", f"Saved to {self.current_file}")

    def save_as(self):
        path = filedialog.asksaveasfilename(defaultextension=".ini")
        if not path:
            return
        self._write_back()
        with open(path, "w") as f:
            self.parser.write(f)
        self.current_file = path
        messagebox.showinfo("Saved As", f"Saved to {path}")

    def _write_back(self):
        section = self.section_var.get()
        # Clear section and rebuild from widgets
        if self.parser.has_section(section):
            self.parser.remove_section(section)
        self.parser.add_section(section)

        for base_key, info in self.attribute_widgets.items():
            default_val = info["default"].get().strip()
            if default_val != "":
                self.parser.set(section, base_key, default_val)

            for house_code, (_, entry, _) in info["overrides"].items():
                val = entry.get().strip()
                if val != "":
                    key = f"{base_key}[{house_code}]"
                    self.parser.set(section, key, val)


if __name__ == "__main__":
    root = tk.Tk()
    app = IniEditor(root)
    root.mainloop()


