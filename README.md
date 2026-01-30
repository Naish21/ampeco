# Ampeco App

Aplicación de escritorio para la gestión y descarga de datos de la API de Ampeco, almacenando la información en una base de datos local DuckDB.

## Contexto del Proyecto

Esta aplicación ha sido diseñada siguiendo el enfoque **SpecDriven Design** y **Clean Architecture**. Su objetivo es sustituir un proceso batch anterior por una herramienta de escritorio robusta, modular y de autoservicio.

### Características Principales
- **Interfaz Gráfica (GUI)**: Desarrollada en Python con **PySide6**.
- **Gestión de Datos**: Descarga de Receipts, Invoices, Transactions y Sessions desde la API de Ampeco.
- **Almacenamiento Local**: Uso de **DuckDB** para persistencia de datos y prevención de duplicados.
- **Exportación**: Generación de archivos PDF y XML.
- **Arquitectura**: Separación clara en capas (UI, Service Layer, Data Layer, API Client) siguiendo principios SOLID.

## Requisitos

- **Python 3.12** o superior.
- Librerías listadas en `requirements.txt`.

## Instalación

1. **Clonar el repositorio** o descargar el código fuente.

2. **Crear un entorno virtual** (recomendado):
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # En Linux/macOS
   # .venv\Scripts\activate   # En Windows
   ```

3. **Instalar dependencias**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Configuración**:
   - La aplicación requiere un archivo `.env` o configuración inicial para las credenciales de la API.
   - Al iniciar la aplicación por primera vez, se puede configurar la API Key y la ruta de la base de datos desde la ventana de configuración.

## Uso

Para iniciar la aplicación, ejecuta el script principal:

```bash
python main.py
```

### Ventana Principal
- **Selección de Fechas**: Elige el rango "Fecha Desde" y "Fecha Hasta". (Nota: No se pueden recoger datos del día presente, solo hasta el día anterior).
- **Botones de Descarga**:
  - `Receipts`, `Invoices`, `Transactions`, `Sessions`: Descarga los datos a la base de datos local.
  - `Tickets PDF`, `Facturas PDF`: Descarga los documentos asociados.
  - `Generar XML`: Genera el XML de facturas del mes.
  - `Descargar Todo`: Ejecuta todas las descargas secuencialmente.
- **Logs**: Puedes ver el archivo de logs desde el botón correspondiente.

### Ventana de Configuración
Desde el menú principal, accede a la configuración para establecer:
- **API Key**: Llave de acceso a la API de Ampeco.
- **DB Path**: Ruta del archivo DuckDB local.
- **Proxy**: Configuración de proxy si es necesario.

## Arquitectura

La aplicación se estructura en los siguientes módulos:
- **UI**: Interfaz de usuario (PySide6).
- **Service Layer**: Lógica de negocio, validación y control de flujo.
- **API Client**: Cliente HTTP (httpx) para comunicación con Ampeco.
- **Data Layer**: Acceso a datos y gestión de DuckDB.

## Testing

Para ejecutar los tests unitarios:
```bash
pytest
```
