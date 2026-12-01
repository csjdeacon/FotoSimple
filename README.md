# FotoSimple 1.1

[![Repositorio](https://img.shields.io/badge/GitHub-FotoSimple-181717?logo=github)](https://github.com/csjdeacon/FotoSimple)

![Captura de FotoSimple](Screenshot_1.png)

Visor y editor básico de imágenes para **Windows 11**, con una interfaz moderna y un flujo de trabajo deliberadamente sencillo.

Es una **reimplementación limpia** inspirada en lo que hacía sencillo el antiguo *ACDSee 6 / ACD FotoCanvas 3* (2002-2004) instalado en `C:\Program Files (x86)\ACD Systems`. No usa código, recursos ni marcas de ACD Systems y no está afiliado a esa empresa.

## Qué incluye

**Explorador**
- Árbol de carpetas con expansión bajo demanda.
- Cuadrícula de miniaturas con vista preliminar y propiedades.
- Vistas **Iconos** y **Detalles**: en detalles se muestra el nombre completo, formato, tamaño y fecha.
- Ordenar por **Nombre, Fecha, Tipo o Tamaño**, en sentido ascendente o descendente.
- Favoritos de carpetas: clic derecho en una carpeta y elegir **Añadir a favoritos**; aparecen arriba en un nodo `★ Favoritos` con icono distinto. Se guardan en `fotosimple_favorites.json`.
- Abrir carpeta o varios archivos, actualizar la lista.
- Visor a pantalla completa: zoom (rueda, `+`/`-`), ajustar, tamaño real, navegación con flechas, rotar y abrir en el editor.
- Presentación de diapositivas.
- Temas claro y oscuro con esquinas redondeadas de Windows 11.

**Editor**
- Se sincroniza con la carpeta activa del explorador; al abrir una imagen de la cuadrícula se carga directamente, sin repetir el diálogo de apertura.
- Lista de imágenes de la carpeta actual en el panel izquierdo; doble clic para abrirlas.
- Ajustes en vivo con vista previa no destructiva: brillo, contraste, gamma, saturación, tono, niveles y nitidez.
- Exposición automática y color automático.
- Geometría: rotar 90°/180°, voltear horizontal y verticalmente, recortar arrastrando, cambiar tamaño y tamaño del lienzo.
- Efectos: sepia, blanco y negro, negativo, desenfoque, detección de bordes, relieve, lápiz, óleo, ruido, quitar ruido y patrón cruzado.
- Añadir texto con fuentes instaladas en Windows, tamaño, negrita, cursiva, subrayado y sombra.
- Dibujar líneas con punta de flecha en uno o ambos extremos, color, grosor y tamaño de flecha.
- Deshacer/Rehacer (20 niveles).
- Guardar / Guardar como JPG, PNG, BMP, GIF, TIFF y WEBP.

## Ejecutar desde el código

Requiere Python 3.10+ con Tkinter y Pillow:

```bat
python -m pip install -r requirements.txt
python main.py
```

## Crear el ejecutable único

```bat
build.bat
```

Genera `dist\FotoSimple.exe`, un ejecutable portable que **no necesita instalar Python** ni runtime adicional. Para distribuir, basta copiar ese archivo.

## Atajos

| Tecla | Acción |
|---|---|
| `←` / `→` | Imagen anterior / siguiente (visor) |
| `+` / `-` | Acercar / alejar |
| `A` / `1` | Ajustar a pantalla / tamaño real |
| `Esc` | Salir del visor |
| Rueda del ratón | Zoom en el editor |
| Botón central arrastrado | Desplazar imagen en el editor |

## Notas

- Los ajustes con deslizadores se calculan sobre una copia reducida mientras arrastras y se aplican a resolución completa al pulsar **Aplicar**.
- Los cambios de efectos y geometría se aplican de forma inmediata y entran en el historial.
- Los archivos originales nunca se sobrescriben salvo que uses **Guardar** sobre la misma ruta.
- Los favoritos se guardan en `fotosimple_favorites.json` junto al ejecutable o al código.