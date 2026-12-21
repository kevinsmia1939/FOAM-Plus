# SPDX-License-Identifier: LGPL-3.0-or-later
"""Additional snappyHexMesh controls for stationary surface selections."""

import FreeCAD
from PySide import QtGui
from FoamPlus.Mesh import SnappyRefinement


def integer(value, minimum=0):
    field = QtGui.QSpinBox()
    field.setRange(minimum, 10)
    field.setValue(value)
    return field


def number(value, length=False):
    field = QtGui.QDoubleSpinBox()
    field.setDecimals(6)
    field.setRange(0 if length else -1e9, 1e9)
    field.setValue(value)
    if length:
        field.setSuffix(" mm")
    return field


class SnappyRefinementPanel(QtGui.QTabWidget):
    def __init__(self, form, obj):
        super().__init__(form.snappySurfaceFrame)
        form.snappySurfaceFrame.layout().addWidget(self, 1, 0, 1, 2)
        self.form = form
        gap = QtGui.QWidget()
        self.addTab(gap, "Gap")
        layout = QtGui.QFormLayout(gap)
        self.gap = integer(obj.GapLevelIncrement)
        self.gap.setSpecialValueText("Off")
        layout.addRow("Extra levels", self.gap)
        hint = QtGui.QLabel("Select opposing faces to refine narrow gaps. Each extra level halves the cell size.")
        hint.setWordWrap(True)
        layout.addRow(hint)

        distance = QtGui.QWidget()
        self.addTab(distance, "Distance")
        layout = QtGui.QGridLayout(distance)
        self.bands = QtGui.QTableWidget(0, 2)
        self.bands.setHorizontalHeaderLabels(["Distance", "Level"])
        self.bands.horizontalHeader().setSectionResizeMode(QtGui.QHeaderView.Stretch)
        self.bands.setMinimumHeight(98)
        self.bands.setMaximumHeight(145)
        self.bands.setToolTip("Increasing outer distances, finest level first. Remove all rows to use refinement thickness.")
        layout.addWidget(self.bands, 0, 0, 1, 2)
        add = QtGui.QPushButton("Add band")
        remove = QtGui.QPushButton("Remove band")
        layout.addWidget(add, 1, 0)
        layout.addWidget(remove, 1, 1)
        add.clicked.connect(self.addBand)
        remove.clicked.connect(self.removeBand)
        for value, level in zip(obj.RefinementDistances, obj.DistanceLevels):
            self.insertBand(value, level)

        wake = QtGui.QGroupBox("Refine wake cylinder")
        self.addTab(wake, "Wake")
        wake.setCheckable(True)
        wake.setChecked(obj.WakeRefinement)
        self.wake = wake
        layout = QtGui.QFormLayout(wake)
        self.direction = [number(v) for v in obj.WakeDirection]
        direction = QtGui.QHBoxLayout()
        for axis, field in zip('XYZ', self.direction):
            field.setSizePolicy(QtGui.QSizePolicy.Ignored, QtGui.QSizePolicy.Fixed)
            field.setMinimumWidth(66)
            field.setToolTip(f"Global {axis} component of downstream direction")
            direction.addWidget(field)
        layout.addRow("Direction XYZ", direction)
        self.length = number(obj.WakeLength.Value, True)
        self.radius = number(obj.WakeRadius.Value, True)
        self.level = integer(obj.WakeLevel, 1)
        layout.addRow("Length", self.length)
        layout.addRow("Radius", self.radius)
        layout.addRow("Level", self.level)
        wake.setToolTip("Starts at the centre of the bounding box of all selected faces.")

        curvature = QtGui.QWidget()
        self.addTab(curvature, "Curvature")
        layout = QtGui.QFormLayout(curvature)
        self.curvature = integer(obj.CurvatureLevels)
        self.curvature.setSpecialValueText("Off")
        layout.addRow("Extra levels", self.curvature)
        hint = QtGui.QLabel("Allow finer cells on curved faces and sharp turns. "
                           "Set the curvature angle in the snappyHexMesh mesh panel.")
        hint.setWordWrap(True)
        layout.addRow(hint)

    def insertBand(self, distance, level):
        row = self.bands.rowCount()
        self.bands.insertRow(row)
        self.bands.setCellWidget(row, 0, number(distance, True))
        self.bands.setCellWidget(row, 1, integer(level))
        self.bands.setCurrentCell(row, 0)

    def addBand(self):
        last = self.bands.rowCount() - 1
        if last < 0:
            self.insertBand(1, 2)
        else:
            self.insertBand(2 * self.bands.cellWidget(last, 0).value(),
                            max(0, self.bands.cellWidget(last, 1).value() - 1))
        self.updateThickness()

    def removeBand(self):
        row = self.bands.currentRow()
        self.bands.removeRow(row if row >= 0 else self.bands.rowCount() - 1)
        self.updateThickness()

    def updateThickness(self):
        enabled = self.isHidden() or not self.bands.rowCount()
        self.form.if_refinethick.setEnabled(enabled)
        self.form.label_refinethick.setEnabled(enabled)

    def values(self):
        rows = range(self.bands.rowCount())
        distances = [self.bands.cellWidget(row, 0).value() for row in rows]
        levels = [self.bands.cellWidget(row, 1).value() for row in rows]
        direction = [field.value() for field in self.direction]
        SnappyRefinement.validate(self.gap.value(), distances, levels, self.wake.isChecked(),
                                  direction, self.length.value(), self.radius.value(), self.level.value())
        return dict(CurvatureLevels=self.curvature.value(),
                    GapLevelIncrement=self.gap.value(), RefinementDistances=distances,
                    DistanceLevels=levels, WakeRefinement=self.wake.isChecked(),
                    WakeDirection=FreeCAD.Vector(*direction), WakeLevel=self.level.value(),
                    WakeLength=FreeCAD.Units.Quantity(self.length.value(), FreeCAD.Units.Length),
                    WakeRadius=FreeCAD.Units.Quantity(self.radius.value(), FreeCAD.Units.Length))
