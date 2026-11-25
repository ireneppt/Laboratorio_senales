"""Imputación de datos faltantes: métodos y forma de medir su error."""
from .ejecutar import METODOS, REFERENCIA, imputar, imputar_panel
from .seleccion import sugerir_explicativas

__all__ = ["imputar", "imputar_panel", "METODOS", "REFERENCIA", "sugerir_explicativas"]
