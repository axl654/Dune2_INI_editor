import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog
from configparser import ConfigParser
from collections import OrderedDict

# ---------------------------------------------------------
# PRE-FLIGHT DUPLICATE CHECKER
# ---------------------------------------------------------

def preflight_check_and_clean(path):
    """
    Reads the INI file as raw text, detects duplicate keys per section,
    interactively asks what to do, and returns a cleaned text string.
    """
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        lines = f.readlines()

    cleaned_lines = lines[:]
    changed = False

    section = None
    keys_seen = {}

    for idx, line in enumerate(lines):
        stripped = line.strip()

        # Section header
        if stripped.startswith("[") and stripped.endswith("]"):
            section = stripped[1:-1].strip()
            keys_seen.setdefault(section, {})
            continue

        # Skip comments/blank lines
        if not stripped or stripped.startswith(";") or stripped.startswith("#"):
            continue

        # Key line
        if "=" in stripped and section is not None:
            key_part = stripped.split("=", 1)[0].strip()
            key_lower = key_part.lower()

            sec_dict = keys_seen.setdefault(section, {})
            sec_dict.setdefault(key_lower, []).append(idx)

    # Process duplicates
    for section_name, key_map in keys_seen.items():
        for key_lower, indices in key_map.items():
            if len(indices) <= 1:
                continue

            print("\n" + "=" * 70)
            print(f"Duplicate key detected in section [{section_name}]: {key_lower}")
            print("Occurrences:\n")

            for i, line_idx in enumerate(indices):
                print(f"  #{i+1} at line {line_idx+1}: {lines[line_idx].rstrip()}")

            first_idx = indices[0]
            start = max(0, first_idx - 3)
            end = min(len(lines), first_idx + 4)

            print("\nContext around first occurrence:")
            for j in range(start, end):
                prefix = ">> " if j == first_idx else "   "
                print(f"{prefix}{j+1:4}: {lines[j].rstrip()}")

            print("\nWhat would you like to do?")
            print("  1) Keep FIRST occurrence, remove all later ones")
            print("  2) Keep LAST occurrence, remove all earlier ones")
            print("  3) Delete ALL occurrences of this key")
            print("  4) Skip (leave as-is)")

            while True:
                choice = input("Enter choice (1/2/3/4): ").strip()
                if choice in {"1", "2", "3", "4"}:
                    break
                print("Invalid choice.")

            if choice == "4":
                continue

            changed = True

            if choice == "1":
                for line_idx in indices[1:]:
                    cleaned_lines[line_idx] = f"; REMOVED DUPLICATE of {key_lower}\n"

            elif choice == "2":
                for line_idx in indices[:-1]:
                    cleaned_lines[line_idx] = f"; REMOVED DUPLICATE of {key_lower}\n"

            elif choice == "3":
                for line_idx in indices:
                    cleaned_lines[line_idx] = f"; REMOVED ALL OCCURRENCES of {key_lower}\n"

    cleaned_text = "".join(cleaned_lines)
    return cleaned_text


# ---------------------------------------------------------
# HOUSE CODES
# ---------------------------------------------------------

HOUSE_CODES = {
    "Atreides (A)": "A",
    "Harkonnen (H)": "H",
    "Ordos (O)": "O",
    "Fremen (F)": "F",
    "Sardaukar (S)": "S",
    "Mercenary (M)": "M",
    "Corrino (C)": "C",
}


# ---------------------------------------------------------
# MAIN GUI CLASS
# ---------------------------------------------------------

class IniEditor:
    def __init__(self, root):
        self.root = root
        self.root.title("INI Editor with House Overrides")

        # Preserve order + case
        self.parser = ConfigParser(dict_type=OrderedDict)
        self.parser.optionxform = str

        self.current_file = None

        # Open button
        tk.Button(root, text="Open INI File", command=self.load_file).pack(pady=5)

        # Section dropdown
        self.section_var = tk.StringVar()
        self.section_menu = tk.OptionMenu(root, self.section_var, ())
        self.section_menu.pack(pady=5)

        # Scrollable frame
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

        # Storage for widgets
        self.attribute_widgets = {}

    # -----------------------------------------------------
    # LOAD FILE
    # -----------------------------------------------------

    def load_file(self):
        path = filedialog.askopenfilename(
            filetypes=[("INI files", "*.ini"), ("All files", "*.*")]
        )
        if not path:
            return

        cleaned_text = preflight_check_and_clean(path)

        self.current_file = path
        self.parser = ConfigParser(dict_type=OrderedDict)
        self.parser.optionxform = str
        self.parser.read_string(cleaned_text)

        menu = self.section_menu["menu"]
        menu.delete(0, "end")

        sections = self.parser.sections()
        if not sections:
            messagebox.showerror("Error", "No sections found.")
            return

        for section in sections:
            menu.add_command(
                label=section,
                command=lambda s=section: self.load_section(s)
            )

        first = sections[0]
        self.section_var.set(first)
        self.load_section(first)

    # -----------------------------------------------------
    # LOAD SECTION
    # -----------------------------------------------------

    def load_section(self, section):
        self.section_var.set(section)

        # Clear old UI
        for widget in self.fields_frame.winfo_children():
            widget.destroy()
        self.attribute_widgets.clear()

        raw_items = OrderedDict(self.parser.items(section))
        grouped = {}

        # Group keys into base + overrides
        for key, value in raw_items.items():
            clean_key = key.strip()

            if "(" in clean_key and clean_key.endswith(")"):
                base, paren = clean_key.split("(", 1)
                base = base.strip()
                house_code = paren[:-1].strip()

                grouped.setdefault(base, {"default": None, "overrides": OrderedDict()})
                grouped[base]["overrides"][house_code] = value

            else:
                base = clean_key
                grouped.setdefault(base, {"default": None, "overrides": OrderedDict()})
                grouped[base]["default"] = value

        # Build UI rows
        row = 0
        for base_key, data in grouped.items():
            # Base label + entry
            tk.Label(self.fields_frame, text=base_key).grid(
                row=row, column=0, sticky="w", padx=5, pady=2
            )
            default_entry = tk.Entry(self.fields_frame, width=25)
            if data["default"] is not None:
                default_entry.insert(0, data["default"])
            default_entry.grid(row=row, column=1, padx=5, pady=2, sticky="w")

            # Override dropdown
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

            # Frame for overrides
            overrides_frame = tk.Frame(self.fields_frame)
            overrides_frame.grid(
                row=row + 1, column=0, columnspan=3, sticky="w", padx=25
            )

            self.attribute_widgets[base_key] = {
                "default": default_entry,
                "overrides_frame": overrides_frame,
                "overrides": OrderedDict()
            }

            # Existing overrides
            for house_code, value in data["overrides"].items():
                self._create_override_row(base_key, house_code, value)

            row += 2


###p2



    # -----------------------------------------------------
    # CREATE OVERRIDE ROW
    # -----------------------------------------------------

    def _create_override_row(self, base_key, house_code, value):
        info = self.attribute_widgets[base_key]
        frame = info["overrides_frame"]

        row = len(info["overrides"])
        label = tk.Label(frame, text=f"{base_key}({house_code})")
        label.grid(row=row, column=0, sticky="w")

        entry = tk.Entry(frame, width=20)
        entry.insert(0, value)
        entry.grid(row=row, column=1, padx=5, pady=1)

        remove_btn = tk.Button(
            frame,
            text="X",
            command=lambda bk=base_key, hc=house_code: self.remove_override(bk, hc)
        )
        remove_btn.grid(row=row, column=2, padx=5)

        info["overrides"][house_code] = (label, entry, remove_btn)

    # -----------------------------------------------------
    # ADD OVERRIDE
    # -----------------------------------------------------

    def add_house_override(self, base_key, choice):
        if choice == "Add override for…":
            return

        house_code = HOUSE_CODES[choice]
        info = self.attribute_widgets[base_key]

        if house_code in info["overrides"]:
            messagebox.showinfo(
                "Already exists",
                f"{base_key}({house_code}) already has an override."
            )
            return

        default_val = info["default"].get()
        self._create_override_row(base_key, house_code, default_val)

    # -----------------------------------------------------
    # REMOVE OVERRIDE
    # -----------------------------------------------------

    def remove_override(self, base_key, house_code):
        info = self.attribute_widgets[base_key]
        label, entry, btn = info["overrides"][house_code]

        label.destroy()
        entry.destroy()
        btn.destroy()

        del info["overrides"][house_code]

    # -----------------------------------------------------
    # POPUP FOR MISSING BASE VALUES
    # -----------------------------------------------------

    def ask_for_missing_base_value(self, base_key, overrides_dict):
        popup = tk.Toplevel(self.root)
        popup.title("Missing Base Value")
        popup.grab_set() # modal

        tk.Label(
            popup,
            text=f"{base_key} has no default value.\n\nExisting overrides:",
            justify="left"
        ).pack(padx=10, pady=5, anchor="w")

        for hc, (_, entry, _) in overrides_dict.items():
            tk.Label(
                popup,
                text=f" {base_key}({hc}) = {entry.get()}",
                justify="left"
            ).pack(anchor="w", padx=20)

        tk.Label(
            popup,
            text="\nPlease enter a base value:",
            justify="left"
        ).pack(padx=10, pady=5, anchor="w")

        value_var = tk.StringVar()
        entry_box = tk.Entry(popup, textvariable=value_var, width=20)
        entry_box.pack(padx=10, pady=5)
        entry_box.focus()

        def confirm():
            if value_var.get().strip() == "":
                messagebox.showerror("Error", "Base value cannot be empty.")
                return
            popup.destroy()

        tk.Button(popup, text="OK", command=confirm).pack(pady=10)

        popup.wait_window()
        return value_var.get().strip()

    # -----------------------------------------------------
    # SAVE LOGIC
    # -----------------------------------------------------

    def save(self):
        if not self.current_file:
            return self.save_as()

        self._write_back()

        with open(self.current_file, "w", encoding="utf-8") as f:
            self.parser.write(f)

        messagebox.showinfo("Saved", f"Saved to {self.current_file}")

    def save_as(self):
        path = filedialog.asksaveasfilename(defaultextension=".ini")
        if not path:
            return

        self._write_back()

        with open(path, "w", encoding="utf-8") as f:
            self.parser.write(f)

        self.current_file = path
        messagebox.showinfo("Saved As", f"Saved to {path}")

    # -----------------------------------------------------
    # WRITE BACK TO PARSER (PRESERVE ORDER)
    # -----------------------------------------------------

    def _write_back(self):
        section = self.section_var.get()
        items = self.attribute_widgets

        # Get the section dict WITHOUT removing the section
        section_dict = self.parser._sections[section]

        # Clear only the keys, not the section itself
        section_dict.clear()

        # Rebuild keys in original order
        for base_key, info in items.items():
            default_val = info["default"].get().strip()
            overrides = info["overrides"]

            # If no default but overrides exist → popup
            if default_val == "" and len(overrides) > 0:
                default_val = self.ask_for_missing_base_value(base_key, overrides)

            # Write base key
            if default_val != "":
                section_dict[base_key] = default_val

            # Sort overrides alphabetically
            sorted_overrides = sorted(overrides.items(), key=lambda x: x[0])

            # Insert overrides immediately after base key
            for house_code, (_, entry, _) in sorted_overrides:
                val = entry.get().strip()
                if val != "":
                    section_dict[f"{base_key}({house_code})"] = val


# ---------------------------------------------------------
# MAIN LOOP
# ---------------------------------------------------------

if __name__ == "__main__":
    root = tk.Tk()
    app = IniEditor(root)
    root.mainloop()
