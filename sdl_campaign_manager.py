"""
SDL Campaign Manager - MVP v0.2
Creates a campaign YAML configuration only.
It does not communicate with instruments, shared folders, the orchestrator, or NOMAD.

Requirements:
    pip install PyQt6 PyYAML

Run:
    python sdl_campaign_manager.py
"""

import sys
from pathlib import Path

import yaml
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFileDialog, QFormLayout,
    QDoubleSpinBox, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
    QMainWindow, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea,
    QTabWidget, QVBoxLayout, QWidget,
)


APP_STYLE = """
QMainWindow { background: #f5f6f8; }
QWidget { font-size: 10pt; }
QTabWidget::pane { border: 1px solid #d8dce3; background: white; }
QTabBar::tab { padding: 9px 16px; }
QTabBar::tab:selected { background: white; border-bottom: 2px solid #2878d0; }
QLineEdit, QPlainTextEdit, QComboBox {
    background: white; border: 1px solid #cbd1da; border-radius: 5px;
    padding: 6px;
}
QPushButton {
    background: #2878d0; color: white; border: 0; border-radius: 5px;
    padding: 8px 15px; font-weight: 600;
}
QPushButton:hover { background: #1f65b3; }
QPushButton#secondary { background: #e7ebf0; color: #202833; }
QPushButton#secondary:hover { background: #d9dfe7; }
QLabel#hint { color: #687386; }
"""


def comma_list(value: str):
    return [item.strip() for item in value.split(",") if item.strip()]



# Standard periodic-table positions: (period, group). Lanthanides and
# actinides are displayed in two separate rows below the main table.
ELEMENTS = [
    ("H", "Hydrogen", 1, 1), ("He", "Helium", 1, 18),
    ("Li", "Lithium", 2, 1), ("Be", "Beryllium", 2, 2),
    ("B", "Boron", 2, 13), ("C", "Carbon", 2, 14),
    ("N", "Nitrogen", 2, 15), ("O", "Oxygen", 2, 16),
    ("F", "Fluorine", 2, 17), ("Ne", "Neon", 2, 18),
    ("Na", "Sodium", 3, 1), ("Mg", "Magnesium", 3, 2),
    ("Al", "Aluminium", 3, 13), ("Si", "Silicon", 3, 14),
    ("P", "Phosphorus", 3, 15), ("S", "Sulfur", 3, 16),
    ("Cl", "Chlorine", 3, 17), ("Ar", "Argon", 3, 18),
    ("K", "Potassium", 4, 1), ("Ca", "Calcium", 4, 2),
    ("Sc", "Scandium", 4, 3), ("Ti", "Titanium", 4, 4),
    ("V", "Vanadium", 4, 5), ("Cr", "Chromium", 4, 6),
    ("Mn", "Manganese", 4, 7), ("Fe", "Iron", 4, 8),
    ("Co", "Cobalt", 4, 9), ("Ni", "Nickel", 4, 10),
    ("Cu", "Copper", 4, 11), ("Zn", "Zinc", 4, 12),
    ("Ga", "Gallium", 4, 13), ("Ge", "Germanium", 4, 14),
    ("As", "Arsenic", 4, 15), ("Se", "Selenium", 4, 16),
    ("Br", "Bromine", 4, 17), ("Kr", "Krypton", 4, 18),
    ("Rb", "Rubidium", 5, 1), ("Sr", "Strontium", 5, 2),
    ("Y", "Yttrium", 5, 3), ("Zr", "Zirconium", 5, 4),
    ("Nb", "Niobium", 5, 5), ("Mo", "Molybdenum", 5, 6),
    ("Tc", "Technetium", 5, 7), ("Ru", "Ruthenium", 5, 8),
    ("Rh", "Rhodium", 5, 9), ("Pd", "Palladium", 5, 10),
    ("Ag", "Silver", 5, 11), ("Cd", "Cadmium", 5, 12),
    ("In", "Indium", 5, 13), ("Sn", "Tin", 5, 14),
    ("Sb", "Antimony", 5, 15), ("Te", "Tellurium", 5, 16),
    ("I", "Iodine", 5, 17), ("Xe", "Xenon", 5, 18),
    ("Cs", "Caesium", 6, 1), ("Ba", "Barium", 6, 2),
    ("La", "Lanthanum", 6, 3), ("Hf", "Hafnium", 6, 4),
    ("Ta", "Tantalum", 6, 5), ("W", "Tungsten", 6, 6),
    ("Re", "Rhenium", 6, 7), ("Os", "Osmium", 6, 8),
    ("Ir", "Iridium", 6, 9), ("Pt", "Platinum", 6, 10),
    ("Au", "Gold", 6, 11), ("Hg", "Mercury", 6, 12),
    ("Tl", "Thallium", 6, 13), ("Pb", "Lead", 6, 14),
    ("Bi", "Bismuth", 6, 15), ("Po", "Polonium", 6, 16),
    ("At", "Astatine", 6, 17), ("Rn", "Radon", 6, 18),
    ("Fr", "Francium", 7, 1), ("Ra", "Radium", 7, 2),
    ("Ac", "Actinium", 7, 3), ("Rf", "Rutherfordium", 7, 4),
    ("Db", "Dubnium", 7, 5), ("Sg", "Seaborgium", 7, 6),
    ("Bh", "Bohrium", 7, 7), ("Hs", "Hassium", 7, 8),
    ("Mt", "Meitnerium", 7, 9), ("Ds", "Darmstadtium", 7, 10),
    ("Rg", "Roentgenium", 7, 11), ("Cn", "Copernicium", 7, 12),
    ("Nh", "Nihonium", 7, 13), ("Fl", "Flerovium", 7, 14),
    ("Mc", "Moscovium", 7, 15), ("Lv", "Livermorium", 7, 16),
    ("Ts", "Tennessine", 7, 17), ("Og", "Oganesson", 7, 18),
]

LANTHANIDES = [
    ("Ce", "Cerium"), ("Pr", "Praseodymium"), ("Nd", "Neodymium"),
    ("Pm", "Promethium"), ("Sm", "Samarium"), ("Eu", "Europium"),
    ("Gd", "Gadolinium"), ("Tb", "Terbium"), ("Dy", "Dysprosium"),
    ("Ho", "Holmium"), ("Er", "Erbium"), ("Tm", "Thulium"),
    ("Yb", "Ytterbium"), ("Lu", "Lutetium"),
]
ACTINIDES = [
    ("Th", "Thorium"), ("Pa", "Protactinium"), ("U", "Uranium"),
    ("Np", "Neptunium"), ("Pu", "Plutonium"), ("Am", "Americium"),
    ("Cm", "Curium"), ("Bk", "Berkelium"), ("Cf", "Californium"),
    ("Es", "Einsteinium"), ("Fm", "Fermium"), ("Md", "Mendelevium"),
    ("No", "Nobelium"), ("Lr", "Lawrencium"),
]


class CampaignManager(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SDL Campaign Manager")
        self.resize(980, 760)
        self.setMinimumSize(820, 650)

        self.tabs = QTabWidget()
        self._build_campaign_tab()
        self._build_materials_tab()
        self._build_computational_tab()
        self._build_deposition_tab()
        self._build_processing_tab()
        self._build_characterization_tab()

        self.output_directory = QLineEdit(str(Path.home() / "Documents" / "SDL_Campaigns"))
        self.output_directory.setReadOnly(True)
        browse_output = QPushButton("Browse…")
        browse_output.setObjectName("secondary")
        browse_output.clicked.connect(self.choose_output_directory)
        output_row = QHBoxLayout()
        output_row.addWidget(QLabel("YAML save folder:"))
        output_row.addWidget(self.output_directory, 1)
        output_row.addWidget(browse_output)

        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setPlaceholderText("The generated YAML configuration will appear here.")
        self.preview.setMinimumHeight(180)

        self.status_label = QLabel("Ready. Complete the campaign details and generate a preview.")
        self.status_label.setObjectName("hint")

        preview_title = QLabel("YAML preview")
        preview_title.setStyleSheet("font-weight: 600; font-size: 11pt;")

        preview_buttons = QHBoxLayout()
        preview_buttons.addWidget(self.status_label)
        preview_buttons.addStretch()
        self.generate_button = QPushButton("Generate preview")
        self.generate_button.setObjectName("secondary")
        self.generate_button.clicked.connect(self.generate_preview)
        self.save_button = QPushButton("Save YAML")
        self.save_button.clicked.connect(self.save_yaml)
        preview_buttons.addWidget(self.generate_button)
        preview_buttons.addWidget(self.save_button)

        root = QVBoxLayout()
        intro = QLabel(
            "Create a campaign configuration file for the SDL orchestration software. "
            "This application only generates YAML; it does not execute experiments."
        )
        intro.setWordWrap(True)
        intro.setObjectName("hint")
        root.addWidget(intro)
        root.addWidget(self.tabs, 3)
        root.addLayout(output_row)
        root.addWidget(preview_title)
        root.addWidget(self.preview, 2)
        root.addLayout(preview_buttons)

        central = QWidget()
        central.setLayout(root)
        self.setCentralWidget(central)

    def make_page(self, hint=None):
        page = QWidget()
        layout = QVBoxLayout(page)
        if hint:
            label = QLabel(hint)
            label.setWordWrap(True)
            label.setObjectName("hint")
            layout.addWidget(label)
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form.setFormAlignment(Qt.AlignmentFlag.AlignTop)
        layout.addLayout(form)
        layout.addStretch()
        return page, form

    def add_line(self, form, label, placeholder="", default=""):
        widget = QLineEdit(default)
        widget.setPlaceholderText(placeholder)
        form.addRow(label, widget)
        return widget

    def add_text(self, form, label, placeholder="", default=""):
        widget = QPlainTextEdit()
        widget.setPlaceholderText(placeholder)
        widget.setPlainText(default)
        widget.setMaximumHeight(85)
        form.addRow(label, widget)
        return widget

    def add_check(self, form, label, checked=True):
        widget = QCheckBox()
        widget.setChecked(checked)
        form.addRow(label, widget)
        return widget

    def _build_campaign_tab(self):
        page, form = self.make_page("Basic information identifying this research campaign.")
        self.campaign_id = self.add_line(form, "Campaign ID", "e.g. CAM_2027_001")
        self.campaign_name = self.add_line(form, "Campaign name", "e.g. CuS-ZnS exploration")
        self.researcher = self.add_line(form, "Researcher / group")
        self.objective = self.add_text(form, "Scientific objective", "What do you want to investigate?")
        self.notes = self.add_text(form, "Additional notes", "Optional campaign notes")
        self.tabs.addTab(page, "1. Campaign")

    def _build_materials_tab(self):
        page = QWidget()
        outer = QVBoxLayout(page)
        hint = QLabel(
            "Select elements by clicking them in the periodic table. "
            "Selected elements are the only element values written to the YAML."
        )
        hint.setWordWrap(True)
        hint.setObjectName("hint")
        outer.addWidget(hint)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        table_widget = QWidget()
        grid = QGridLayout(table_widget)
        grid.setSpacing(3)

        self.element_buttons = {}
        for symbol, name, period, group in ELEMENTS:
            button = QPushButton(symbol)
            button.setCheckable(True)
            button.setFixedSize(43, 39)
            button.setToolTip(name)
            button.setStyleSheet(
                "QPushButton { background: #edf1f6; color: #263445; "
                "border: 1px solid #cbd3dd; padding: 2px; }"
                "QPushButton:checked { background: #2878d0; color: white; "
                "border: 1px solid #185da8; }"
            )
            self.element_buttons[symbol] = button
            grid.addWidget(button, period - 1, group - 1)

        # f-block rows, visually separated below the main periodic table.
        grid.addWidget(QLabel("Lanthanides"), 7, 0, 1, 2)
        for index, (symbol, name) in enumerate(LANTHANIDES):
            button = QPushButton(symbol)
            button.setCheckable(True)
            button.setFixedSize(43, 39)
            button.setToolTip(name)
            button.setStyleSheet(
                "QPushButton { background: #f2edf8; color: #49345f; "
                "border: 1px solid #d5c8e2; padding: 2px; }"
                "QPushButton:checked { background: #2878d0; color: white; }"
            )
            self.element_buttons[symbol] = button
            grid.addWidget(button, 8, index + 2)

        grid.addWidget(QLabel("Actinides"), 9, 0, 1, 2)
        for index, (symbol, name) in enumerate(ACTINIDES):
            button = QPushButton(symbol)
            button.setCheckable(True)
            button.setFixedSize(43, 39)
            button.setToolTip(name)
            button.setStyleSheet(
                "QPushButton { background: #f2edf8; color: #49345f; "
                "border: 1px solid #d5c8e2; padding: 2px; }"
                "QPushButton:checked { background: #2878d0; color: white; }"
            )
            self.element_buttons[symbol] = button
            grid.addWidget(button, 10, index + 2)

        scroll.setWidget(table_widget)
        outer.addWidget(scroll)

        selection_row = QHBoxLayout()
        self.selected_elements_label = QLabel("Selected elements: none")
        self.selected_elements_label.setObjectName("hint")
        clear_button = QPushButton("Clear selection")
        clear_button.setObjectName("secondary")
        clear_button.clicked.connect(self.clear_element_selection)
        selection_row.addWidget(self.selected_elements_label, 1)
        selection_row.addWidget(clear_button)
        outer.addLayout(selection_row)

        for button in self.element_buttons.values():
            button.toggled.connect(self.update_selected_elements)

        material_form = QFormLayout()
        self.material_system = self.add_line(material_form, "Material system", "e.g. Cu-Zn-S")
        self.phases = self.add_line(material_form, "Candidate phases", "e.g. CuS, ZnS, Cu2S")
        self.compositions = self.add_text(
            material_form, "Candidate compositions",
            "Optional: one composition or description per line"
        )
        outer.addLayout(material_form)
        self.tabs.addTab(page, "2. Materials")

    def selected_elements(self):
        # Periodic-table order, not click order.
        ordered_symbols = [item[0] for item in ELEMENTS]
        ordered_symbols += [item[0] for item in LANTHANIDES]
        ordered_symbols += [item[0] for item in ACTINIDES]
        return [symbol for symbol in ordered_symbols
                if self.element_buttons[symbol].isChecked()]

    def update_selected_elements(self):
        selected = self.selected_elements()
        self.selected_elements_label.setText(
            "Selected elements: " + (", ".join(selected) if selected else "none")
        )

    def clear_element_selection(self):
        for button in self.element_buttons.values():
            button.setChecked(False)

    def _build_computational_tab(self):
        page, form = self.make_page(
            "Record which computational resources are relevant to this campaign. "
            "The GUI does not query these services."
        )
        self.use_mp = self.add_check(form, "Use Materials Project", True)
        self.use_mattersim = self.add_check(form, "Use MatterSim", True)
        self.use_calphad = self.add_check(form, "Use Thermo-Calc / CALPHAD", True)
        self.computational_notes = self.add_text(
            form, "Notes / references",
            "Optional database queries, project IDs, database versions or local references"
        )
        self.tabs.addTab(page, "3. Computational")

    def _build_deposition_tab(self):
        page, form = self.make_page(
            "Describe the intended combinatorial deposition. Detailed instrument-specific "
            "parameters can be added to the YAML schema as the workflow is finalized."
        )
        self.deposition_enabled = self.add_check(form, "Enable deposition", True)
        self.deposition_method = QComboBox()
        self.deposition_method.addItems(["Sputtering", "Co-sputtering", "Other"])
        form.addRow("Deposition method", self.deposition_method)
        self.source_materials = self.add_line(form, "Source materials", "Cu, Zn (or target names)")
        self.substrate = self.add_line(form, "Substrate", "e.g. fused silica")
        self.sample_geometry = self.add_line(form, "Sample geometry", "e.g. circular substrate")
        self.deposition_recipe = self.add_line(
            form, "Recipe reference", "Optional recipe name or relative file reference"
        )
        self.deposition_notes = self.add_text(
            form, "Deposition notes", "Optional gradient, layout or process details"
        )
        self.tabs.addTab(page, "4. Deposition")

    def _build_processing_tab(self):
        page, form = self.make_page(
            "Configure the post-deposition treatment. Temperature and duration are descriptive "
            "campaign settings; instrument safety limits remain the responsibility of the RTP software."
        )
        self.processing_enabled = self.add_check(form, "Enable post-processing", True)
        self.processing_method = QComboBox()
        self.processing_method.addItems(["Sulfurization", "Oxidation", "Annealing", "Other"])
        form.addRow("Treatment", self.processing_method)
        self.atmosphere = self.add_line(form, "Atmosphere", "e.g. sulfur-containing atmosphere")
        # These are provisional GUI input bounds, not instrument safety limits.
        # Replace them with the validated operating envelope of the actual RTP unit.
        self.temperature = QDoubleSpinBox()
        self.temperature.setRange(0.0, 1500.0)
        self.temperature.setDecimals(1)
        self.temperature.setSuffix(" °C")
        self.temperature.setSpecialValueText("Not specified")
        self.temperature.setValue(0.0)
        form.addRow("Target temperature", self.temperature)

        self.duration = QDoubleSpinBox()
        self.duration.setRange(0.0, 600.0)
        self.duration.setDecimals(1)
        self.duration.setSuffix(" min")
        self.duration.setSpecialValueText("Not specified")
        self.duration.setValue(0.0)
        form.addRow("Duration", self.duration)
        self.processing_recipe = self.add_line(
            form, "Recipe reference", "Optional recipe name or relative file reference"
        )
        self.processing_notes = self.add_text(form, "Processing notes", "Optional ramp, gas or cooling details")
        self.tabs.addTab(page, "5. Processing")

    def _build_characterization_tab(self):
        page, form = self.make_page(
            "Select the measurements planned for this campaign. Instrument assignment and "
            "measurement-specific settings can be expanded once the configuration schema is agreed."
        )
        self.char_checks = {}
        techniques = [
            ("hyperspectral_reflection", "Hyperspectral reflection"),
            ("hyperspectral_transmission", "Hyperspectral transmission"),
            ("sheet_resistance_dark", "Sheet resistance (dark)"),
            ("sheet_resistance_illuminated", "Sheet resistance (under illumination)"),
            ("xrd", "X-ray diffraction (XRD)"),
            ("raman", "Raman spectroscopy"),
            ("sem_eds", "SEM / EDS"),
            ("profilometry", "Profilometry / thickness"),
        ]
        for key, label in techniques:
            self.char_checks[key] = self.add_check(form, label, key in {
                "hyperspectral_reflection", "hyperspectral_transmission",
                "sheet_resistance_dark", "sheet_resistance_illuminated", "xrd"
            })
        self.coordinates = self.add_text(
            form, "Measurement coordinates",
            "Optional: one coordinate per line, e.g. x_mm, y_mm"
        )
        self.characterization_notes = self.add_text(
            form, "Characterization notes", "Optional measurement details or protocol references"
        )
        self.tabs.addTab(page, "6. Characterization")

    def build_config(self):
        campaign_id = self.campaign_id.text().strip()
        campaign_name = self.campaign_name.text().strip()
        elements = self.selected_elements()

        errors = []
        if not campaign_id:
            errors.append("Campaign ID is required.")
        if not campaign_name:
            errors.append("Campaign name is required.")
        if not elements:
            errors.append("Enter at least one element.")

        if errors:
            raise ValueError("\n".join(errors))

        def optional_text(widget):
            value = widget.text().strip()
            return value or None

        def optional_area(widget):
            value = widget.toPlainText().strip()
            return value or None

        def optional_line(value):
            return value if value not in ("", None) else None

        characterization = []
        for key, checkbox in self.char_checks.items():
            if checkbox.isChecked():
                characterization.append({
                    "technique": key,
                    "enabled": True,
                })

        candidate_compositions = [
            line.strip() for line in self.compositions.toPlainText().splitlines()
            if line.strip()
        ]

        config = {
            "schema_version": "1.0",
            "campaign": {
                "id": campaign_id,
                "name": campaign_name,
                "researcher": optional_text(self.researcher),
                "objective": optional_area(self.objective),
                "notes": optional_area(self.notes),
            },
            "materials": {
                "elements": elements,
                "material_system": optional_text(self.material_system),
                "candidate_phases": comma_list(self.phases.text()),
                "candidate_compositions": candidate_compositions,
            },
            "computational": {
                "materials_project": {"enabled": self.use_mp.isChecked()},
                "mattersim": {"enabled": self.use_mattersim.isChecked()},
                "calphad": {"enabled": self.use_calphad.isChecked()},
                "notes": optional_area(self.computational_notes),
            },
            "synthesis": {
                "deposition": {
                    "enabled": self.deposition_enabled.isChecked(),
                    "method": self.deposition_method.currentText(),
                    "source_materials": comma_list(self.source_materials.text()),
                    "substrate": optional_text(self.substrate),
                    "sample_geometry": optional_text(self.sample_geometry),
                    "recipe_reference": optional_text(self.deposition_recipe),
                    "notes": optional_area(self.deposition_notes),
                },
                "post_processing": {
                    "enabled": self.processing_enabled.isChecked(),
                    "method": self.processing_method.currentText(),
                    "atmosphere": optional_text(self.atmosphere),
                    "target_temperature_c": (
                        self.temperature.value() if self.temperature.value() > 0 else None
                    ),
                    "duration_min": (
                        self.duration.value() if self.duration.value() > 0 else None
                    ),
                    "recipe_reference": optional_text(self.processing_recipe),
                    "notes": optional_area(self.processing_notes),
                },
            },
            "characterization": characterization,
            "measurement_coordinates": [
                line.strip() for line in self.coordinates.toPlainText().splitlines()
                if line.strip()
            ],
            "characterization_notes": optional_area(self.characterization_notes),
        }

        # Remove empty optional values to keep the generated YAML compact.
        def prune(value):
            if isinstance(value, dict):
                return {
                    key: pruned for key, item in value.items()
                    if (pruned := prune(item)) is not None
                }
            if isinstance(value, list):
                return [pruned for item in value if (pruned := prune(item)) is not None]
            if value == "" or value == []:
                return None
            return value

        return prune(config)

    def generate_preview(self):
        try:
            config = self.build_config()
            rendered = yaml.safe_dump(
                config, sort_keys=False, allow_unicode=True, default_flow_style=False
            )
            self.preview.setPlainText(rendered)
            self.status_label.setText("Configuration generated. Review it before saving.")
        except ValueError as exc:
            QMessageBox.warning(self, "Missing information", str(exc))
            self.status_label.setText("Please correct the required fields.")

    def choose_output_directory(self):
        current = self.output_directory.text().strip()
        selected = QFileDialog.getExistingDirectory(
            self, "Choose YAML output folder", current or str(Path.home())
        )
        if selected:
            self.output_directory.setText(selected)

    def save_yaml(self):
        try:
            config = self.build_config()
        except ValueError as exc:
            QMessageBox.warning(self, "Missing information", str(exc))
            return

        rendered = yaml.safe_dump(
            config, sort_keys=False, allow_unicode=True, default_flow_style=False
        )
        output_dir = Path(self.output_directory.text().strip()).expanduser()
        if not self.output_directory.text().strip():
            QMessageBox.warning(self, "Output folder required", "Choose a folder for the YAML file.")
            return
        default_name = f"{self.campaign_id.text().strip()}_experiment_setup.yaml"
        path, _ = QFileDialog.getSaveFileName(
            self, "Save campaign YAML", str(output_dir / default_name),
            "YAML files (*.yaml *.yml)"
        )
        if not path:
            return
        if Path(path).suffix.lower() not in {".yaml", ".yml"}:
            path += ".yaml"

        try:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            Path(path).write_text(rendered, encoding="utf-8")
            self.preview.setPlainText(rendered)
            self.status_label.setText(f"Saved: {path}")
            QMessageBox.information(self, "YAML saved", f"Campaign setup saved to:\n{path}")
        except OSError as exc:
            QMessageBox.critical(self, "Save failed", str(exc))


def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(APP_STYLE)
    window = CampaignManager()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
