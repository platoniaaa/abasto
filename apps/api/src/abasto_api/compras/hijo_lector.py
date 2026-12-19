"""El proceso hijo que lee una planilla con topes del sistema operativo (revisión 12-12-2026, cuarta vuelta).

Lo lanza `aislado` como un intérprete nuevo (`python -I -m abasto_api.compras.hijo_lector <memoria_bytes> <cpu_s>`), no como
un fork de la API. Lo primero que hace, antes de leer un solo byte del archivo, es ponerse los topes:

- Linux (Render y CI): `RLIMIT_AS` para la memoria, `RLIMIT_CPU` para la CPU y `RLIMIT_FSIZE` para lo que escribe.
- Windows (desarrollo): un Job Object con tope de memoria comprometida y de tiempo de CPU del proceso.

Recibe el trabajo en la entrada estándar (un pickle que arma la API: tipo, ruta del archivo en disco, nombre y opciones),
lee el archivo desde disco, corre `lector.analizar` y deja el resultado en el archivo `salida` del trabajo:
`("ok", analisis)`, `("invalido", codigo, mensaje)`, `("memoria",)` o `("error", texto)`. Si el sistema lo mata por pasarse,
no deja nada y la API lo trata como un archivo demasiado pesado.
"""

import os
import pickle
import sys
import traceback
from pathlib import Path
from typing import Any

SALIDA_MEMORIA = 3
"""Código de salida cuando la memoria se acabó y ni siquiera se pudo escribir el resultado."""


if sys.platform == "win32":

    def _limitar_windows(memoria: int, cpu_s: int) -> None:
        import ctypes  # noqa: PLC0415
        from ctypes import wintypes  # noqa: PLC0415

        class LimiteBasico(ctypes.Structure):
            _fields_ = [  # noqa: RUF012 -- formato de ctypes
                ("PerProcessUserTimeLimit", ctypes.c_int64),
                ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", wintypes.DWORD),
                ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t),
                ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t),
                ("PriorityClass", wintypes.DWORD),
                ("SchedulingClass", wintypes.DWORD),
            ]

        class ContadoresIo(ctypes.Structure):
            _fields_ = [(n, ctypes.c_ulonglong) for n in ("lecturas", "escrituras", "otras", "leido", "escrito", "otro")]  # noqa: RUF012

        class LimiteExtendido(ctypes.Structure):
            _fields_ = [  # noqa: RUF012
                ("Basico", LimiteBasico),
                ("Io", ContadoresIo),
                ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t),
            ]

        limite_tiempo_proceso = 0x0002
        limite_memoria_proceso = 0x0100
        matar_al_cerrar = 0x2000
        informacion_extendida = 9

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateJobObjectW.restype = wintypes.HANDLE
        kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        kernel.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]

        trabajo = kernel.CreateJobObjectW(None, None)
        if not trabajo:
            raise OSError(ctypes.get_last_error(), "CreateJobObjectW")
        info = LimiteExtendido()
        info.Basico.LimitFlags = limite_tiempo_proceso | limite_memoria_proceso | matar_al_cerrar
        info.Basico.PerProcessUserTimeLimit = cpu_s * 10_000_000  # en unidades de 100 ns
        info.ProcessMemoryLimit = memoria
        if not kernel.SetInformationJobObject(trabajo, informacion_extendida, ctypes.byref(info), ctypes.sizeof(info)):
            raise OSError(ctypes.get_last_error(), "SetInformationJobObject")
        if not kernel.AssignProcessToJobObject(trabajo, kernel.GetCurrentProcess()):
            raise OSError(ctypes.get_last_error(), "AssignProcessToJobObject")

else:

    def _limitar_unix(memoria: int, cpu_s: int) -> None:
        import resource  # noqa: PLC0415 -- solo existe en Unix

        resource.setrlimit(resource.RLIMIT_AS, (memoria, memoria))
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_s, cpu_s + 5))
        # Lo único que escribe es el resultado: no más que la memoria que tiene.
        resource.setrlimit(resource.RLIMIT_FSIZE, (memoria, memoria))


def limitar(memoria: int, cpu_s: int) -> None:
    """Se pone los topes a sí mismo. Sin un mecanismo conocido no sigue: leer sin topes es lo que se quiere evitar."""
    if sys.platform == "win32":
        _limitar_windows(memoria, cpu_s)
    else:
        _limitar_unix(memoria, cpu_s)


def _escribir(salida: Path, resultado: tuple[Any, ...]) -> None:
    salida.write_bytes(pickle.dumps(resultado, protocol=pickle.HIGHEST_PROTOCOL))


def principal(argv: list[str]) -> int:
    memoria, cpu_s = int(argv[1]), int(argv[2])
    limitar(memoria, cpu_s)
    trabajo: dict[str, Any] = pickle.loads(sys.stdin.buffer.read())  # noqa: S301 -- lo arma la API, no el archivo
    salida = Path(trabajo["salida"])
    try:
        from abasto_api.compras import lector  # noqa: PLC0415 -- se importa ya con los topes puestos

        contenido = Path(trabajo["ruta"]).read_bytes()
        analisis = lector.analizar(trabajo["tipo"], contenido, trabajo["nombre"], **trabajo["opciones"])
        del contenido
        _escribir(salida, ("ok", analisis))
    except MemoryError:
        try:
            _escribir(salida, ("memoria",))
        except MemoryError:
            os._exit(SALIDA_MEMORIA)
    except Exception as error:  # noqa: BLE001 -- todo lo que no sea un archivo inválido se informa tal cual
        from abasto_api.compras import lector  # noqa: PLC0415

        if isinstance(error, lector.ArchivoInvalido):
            _escribir(salida, ("invalido", error.codigo, str(error)))
        else:
            _escribir(salida, ("error", "".join(traceback.format_exception(error))[-4000:]))
    return 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv))
