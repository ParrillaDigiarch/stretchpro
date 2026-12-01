"""
Paquete `algorithms`: contiene la lógica pura de procesamiento de imágenes
(MCA y utilidades), sin ninguna dependencia de la interfaz gráfica.

Mantener esta separación (algorithms/ vs gui/) es lo que te permite:
- Testear los algoritmos sin abrir ninguna ventana.
- Reutilizarlos desde un notebook, un script CLI, o la GUI, sin duplicar código.
- Congelar el .exe sin arrastrar imports de matplotlib/jupyter/etc. si algún día
  los usas solo en notebooks de análisis.
"""
