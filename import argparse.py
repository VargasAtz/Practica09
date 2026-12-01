import argparse
import json
import os
import time
import tkinter as tk
from tkinter import ttk

import cv2
import numpy as np

try:
    import serial
    import serial.tools.list_ports
except ImportError:
    serial = None

# ----------------------- CONFIGURACION FIJA -----------------------
ARCHIVO_CONFIG = "config_fresas.json"
V_CAM, V_MASK = "Camara - Clasificador de Fresas", "Mascara"

EJE_MOVIMIENTO = 0   # 0 = la banda mueve las fresas en X (izq<->der), 1 = en Y
SENTIDO = 1          # 1 = hacia derecha/abajo, -1 = hacia izquierda/arriba
DIST_MAX_SEGUIMIENTO = 90   # px maximos que se mueve una fresa entre frames
FRAMES_MAX_PERDIDO = 8

# (clave, etiqueta completa, valor por defecto, maximo, grupo)
PARAMS = [
    ("h_bajo",     "Matiz rojo bajo max (H)",    10,   30,    "Color Rojo (HSV)"),
    ("h_alto",     "Matiz rojo alto min (H)",    170,  180,   "Color Rojo (HSV)"),
    ("s_min",      "Saturacion minima (S)",      90,   255,   "Color Rojo (HSV)"),
    ("v_min",      "Brillo minimo (V)",          50,   255,   "Color Rojo (HSV)"),
    ("umbral",     "Umbral segmentacion (S)",    60,   255,   "Deteccion y Escala"),
    ("area_min",   "Area minima (px)",           1500, 20000, "Deteccion y Escala"),
    ("px_mm10",    "Calibracion (px/mm x10)",    65,   300,   "Deteccion y Escala"),
    ("madura_min", "Madurez min (% rojo)",       85,   100,   "Criterios de Clasificacion"),
    ("madura_max", "Madurez max / podrida (%)",  95,   100,   "Criterios de Clasificacion"),
    ("tam_min",    "Tamano minimo (mm)",         25,   100,   "Criterios de Clasificacion"),
    ("tam_max",    "Tamano maximo (mm)",         40,   100,   "Criterios de Clasificacion"),
    ("linea",      "Posicion linea decision (%)",50,   100,   "Banda y Servos"),
    ("ret1",       "Retardo Servo 1 (x10 ms)",   100,  300,   "Banda y Servos"),
    ("ret2",       "Retardo Servo 2 (x10 ms)",   150,  300,   "Banda y Servos"),
]

# Colores BGR para OpenCV
COLOR = {
    "OK":  (0, 200, 0),     # Verde: Madura (85% - 95%) y tamano OK
    "D1":  (0, 200, 255),   # Amarillo: No madura (< 85%)
    "POD": (200, 0, 200),   # Morado: Podrida (> 95%) -> envia D1 a ESP32
    "D2":  (255, 120, 0),   # Azul/Naranja: Fuera de tamano -> envia D2 a ESP32
}

TEXTO = {
    "OK":  "MADURA (PASA)",
    "D1":  "NO MADURA",
    "POD": "PODRIDA",
    "D2":  "TAMANO",
}


# ----------------------- COMUNICACION ESP32 -----------------------
class Esp32:
    def __init__(self, puerto):
        self.ser = None
        self.banda = None
        self._buf = ""
        if puerto is None:
            print("[SIMULACION] No se usara la ESP32.")
            return
        if serial is None:
            print("Falta pyserial: pip install pyserial  (modo simulacion)")
            return
        if puerto == "auto":
            puerto = self._buscar()
        if puerto is None:
            print("No se encontro la ESP32 (modo simulacion). Usa --puerto.")
            return
        try:
            self.ser = serial.Serial(puerto, 115200, timeout=0)
            time.sleep(2)
            print(f"ESP32 conectada en {puerto}")
        except serial.SerialException as e:
            print(f"No se pudo abrir {puerto}: {e} (modo simulacion)")

    @staticmethod
    def _buscar():
        claves = ("CP210", "CH340", "CH910", "UART", "USB", "Silicon")
        for p in serial.tools.list_ports.comports():
            info = (p.description or "") + (p.manufacturer or "")
            if any(k.lower() in info.lower() for k in claves):
                return p.device
        return None

    @property
    def conectada(self):
        return self.ser is not None

    def enviar(self, txt):
        if self.ser:
            try:
                self.ser.write((txt + "\n").encode())
            except serial.SerialException:
                pass
        elif not txt.startswith("CFG"):
            print(f"[SIM] -> {txt}")

    def leer(self):
        if not self.ser:
            return
        try:
            datos = self.ser.read(self.ser.in_waiting or 1).decode(errors="ignore")
        except serial.SerialException:
            return
        self._buf += datos
        while "\n" in self._buf:
            linea, self._buf = self._buf.split("\n", 1)
            linea = linea.strip()
            if linea.startswith("BANDA,"):
                self.banda = linea.endswith("1")


# ----------------------- SEGUIMIENTO SIMPLE -----------------------
class Seguidor:
    """Asigna un ID a cada fresa para decidir una sola vez al cruzar la linea."""

    def __init__(self):
        self.objs = {}
        self.sig = 1

    def actualizar(self, centros):
        ids, usados = [], set()
        for c in centros:
            mejor, mejor_d = None, DIST_MAX_SEGUIMIENTO
            for oid, o in self.objs.items():
                if oid in usados:
                    continue
                d = np.hypot(c[0] - o["pos"][0], c[1] - o["pos"][1])
                if d < mejor_d:
                    mejor, mejor_d = oid, d
            if mejor is None:
                mejor = self.sig
                self.sig += 1
                self.objs[mejor] = {"pos": c, "prev": c, "decidido": False, "perdido": 0}
            else:
                o = self.objs[mejor]
                o["prev"], o["pos"], o["perdido"] = o["pos"], c, 0
            usados.add(mejor)
            ids.append(mejor)
        for oid in list(self.objs):
            if oid not in usados:
                self.objs[oid]["perdido"] += 1
                if self.objs[oid]["perdido"] > FRAMES_MAX_PERDIDO:
                    del self.objs[oid]
        return ids


# ----------------------- PARAMETROS Y CONFIG -----------------------
def cargar_config():
    if os.path.exists(ARCHIVO_CONFIG):
        try:
            with open(ARCHIVO_CONFIG) as f:
                return json.load(f)
        except (OSError, ValueError):
            pass
    return {}


def guardar_config(p):
    with open(ARCHIVO_CONFIG, "w") as f:
        json.dump({k: p[k] for k, _, _, _, _ in PARAMS}, f, indent=2)
    print(f"Parametros guardados en {ARCHIVO_CONFIG}")


# ----------------------- INTERFAZ GRAFICA MODERNA -----------------------
class PanelControl:
    def __init__(self, callbacks):
        self.callbacks = callbacks
        self.abierto = True
        self.vars = {}

        self.root = tk.Tk()
        self.root.title("Panel de Calibracion - Fresas")
        self.root.configure(bg="#181825")
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self._cerrar)

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TFrame", background="#181825")
        style.configure("Card.TLabelframe", background="#1e1e2e", foreground="#89b4fa",
                        borderwidth=1, relief="solid")
        style.configure("Card.TLabelframe.Label", background="#1e1e2e", foreground="#89b4fa",
                        font=("Segoe UI", 9, "bold"))
        style.configure("Param.TLabel", background="#1e1e2e", foreground="#cdd6f4",
                        font=("Segoe UI", 9))
        style.configure("Val.TLabel", background="#1e1e2e", foreground="#a6e3a1",
                        font=("Consolas", 9, "bold"), width=5, anchor="e")
        style.configure("Horizontal.TScale", background="#1e1e2e", troughcolor="#313244")

        header = tk.Frame(self.root, bg="#11111b", pady=10, padx=14)
        header.pack(fill="x")
        tk.Label(header, text="CLASIFICADOR DE FRESAS", bg="#11111b", fg="#cdd6f4",
                 font=("Segoe UI", 11, "bold")).pack(anchor="w")
        self.lbl_estado = tk.Label(header, text="Madura: 85%-95% | <85% No madura | >95% Podrida",
                                   bg="#11111b", fg="#a6adc8", font=("Segoe UI", 8))
        self.lbl_estado.pack(anchor="w")

        main_frame = ttk.Frame(self.root, padding=10)
        main_frame.pack(fill="both", expand=True)

        cfg = cargar_config()
        grupos = {}

        for clave, etq, defecto, maximo, grupo in PARAMS:
            if grupo not in grupos:
                lf = ttk.LabelFrame(main_frame, text=f" {grupo} ", style="Card.TLabelframe",
                                    padding=(10, 5))
                lf.pack(fill="x", pady=4)
                grupos[grupo] = lf

            fila = tk.Frame(grupos[grupo], bg="#1e1e2e")
            fila.pack(fill="x", pady=2)

            val_inicial = min(cfg.get(clave, defecto), maximo)
            var = tk.IntVar(value=val_inicial)
            self.vars[clave] = var

            ttk.Label(fila, text=etq, style="Param.TLabel", width=26).pack(side="left")

            lbl_val = ttk.Label(fila, text=str(val_inicial), style="Val.TLabel")
            lbl_val.pack(side="right")

            scale = ttk.Scale(
                fila, from_=0, to=maximo, variable=var, orient="horizontal", length=170,
                command=lambda v, l=lbl_val: l.config(text=str(int(float(v))))
            )
            scale.pack(side="right", padx=(6, 6))

        btn_frame = tk.Frame(self.root, bg="#181825", padx=10, pady=8)
        btn_frame.pack(fill="x")

        botones = [
            ("Banda ON/OFF (B)", "#89b4fa", "#11111b", self.callbacks["banda"]),
            ("Ver Mascara (M)",  "#cba6f7", "#11111b", self.callbacks["mascara"]),
            ("Guardar Config (G)", "#a6e3a1", "#11111b", self.callbacks["guardar"]),
            ("Reiniciar Cont. (R)", "#fab387", "#11111b", self.callbacks["reiniciar"]),
        ]

        for i, (texto, bg_c, fg_c, cmd) in enumerate(botones):
            b = tk.Button(
                btn_frame, text=texto, bg=bg_c, fg=fg_c, activebackground="#cdd6f4",
                font=("Segoe UI", 8, "bold"), relief="flat", cursor="hand2",
                padx=8, pady=6, command=cmd
            )
            b.grid(row=i // 2, column=i % 2, sticky="ew", padx=3, pady=3)

        btn_frame.columnconfigure(0, weight=1)
        btn_frame.columnconfigure(1, weight=1)

    def _cerrar(self):
        self.abierto = False

    def leer_params(self):
        p = {clave: var.get() for clave, var in self.vars.items()}
        p["px_mm"] = max(1, p["px_mm10"]) / 10.0
        return p

    def notificar(self, mensaje):
        self.lbl_estado.config(text=mensaje, fg="#a6e3a1")

    def actualizar(self):
        if self.abierto:
            self.root.update_idletasks()
            self.root.update()

    def destruir(self):
        try:
            self.root.destroy()
        except tk.TclError:
            pass


# ----------------------- VISION -----------------------
def detectar(frame, p):
    h, w = frame.shape[:2]
    hsv = cv2.cvtColor(cv2.GaussianBlur(frame, (7, 7), 0), cv2.COLOR_BGR2HSV)

    _, mask = cv2.threshold(hsv[:, :, 1], p["umbral"], 255, cv2.THRESH_BINARY)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, k, iterations=2)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, k, iterations=2)

    r1 = cv2.inRange(hsv, (0, p["s_min"], p["v_min"]), (p["h_bajo"], 255, 255))
    r2 = cv2.inRange(hsv, (p["h_alto"], p["s_min"], p["v_min"]), (180, 255, 255))
    rojo = cv2.bitwise_or(r1, r2)

    contornos, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    dets = []
    for c in contornos:
        area = cv2.contourArea(c)
        if area < p["area_min"]:
            continue
        x, y, bw, bh = cv2.boundingRect(c)
        completa = x > 2 and y > 2 and x + bw < w - 2 and y + bh < h - 2

        mc = np.zeros(mask.shape, np.uint8)
        cv2.drawContours(mc, [c], -1, 255, -1)

        # Mascara solo de la parte roja (excluye las hojas verdes del tallo)
        solo_rojo = cv2.bitwise_and(rojo, mc)
        n_rojo = cv2.countNonZero(solo_rojo)
        pct = min(1.0, n_rojo / area)

        # Medir tamano sobre el cuerpo rojo si hay suficiente area roja; si no, sobre el contorno
        cont_medida = c
        if n_rojo > p["area_min"] * 0.4:
            conts_r, _ = cv2.findContours(solo_rojo, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            if conts_r:
                cont_medida = max(conts_r, key=cv2.contourArea)

        (cx, cy), (rw, rh), _ = cv2.minAreaRect(cont_medida)
        # Diametro ecuatorial (ancho real sin hojas) en mm
        diam_mm = min(rw, rh) / p["px_mm"]

        dets.append({
            "contorno": c,
            "centro": (int(cx), int(cy)),
            "bbox": (x, y, bw, bh),
            "diam_mm": diam_mm,
            "pct": pct,
            "completa": completa,
        })
    return dets, mask


def decidir(pct, diam_mm, p):
    pct_100 = pct * 100.0
    if pct_100 < p["madura_min"]:
        return "D1"    # Menor a 85% -> No madura (Servo 1)
    if pct_100 > p["madura_max"]:
        return "POD"   # Mayor a 95% -> Podrida (se envia como D1 al Servo 1)
    if not (p["tam_min"] <= diam_mm <= p["tam_max"]):
        return "D2"    # Madura (85%-95%) pero fuera de tamano (Servo 2)
    return "OK"        # Madura (85%-95%) y tamano correcto


# ----------------------- PROGRAMA PRINCIPAL -----------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--camara", type=int, default=1)
    ap.add_argument("--puerto", default="auto")
    ap.add_argument("--sin-esp", action="store_true")
    args = ap.parse_args()

    cap = cv2.VideoCapture(args.camara)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    if not cap.isOpened():
        raise SystemExit("No se pudo abrir la camara")

    esp = Esp32(None if args.sin_esp else args.puerto)
    seguidor = Seguidor()
    estado = {"cont": {"OK": 0, "D1": 0, "POD": 0, "D2": 0}, "ver_mask": False}

    def toggle_banda():
        esp.enviar("BELT")
        panel.notificar("Comando BELT enviado a ESP32")

    def toggle_mascara():
        estado["ver_mask"] = not estado["ver_mask"]
        if not estado["ver_mask"]:
            try:
                cv2.destroyWindow(V_MASK)
            except cv2.error:
                pass

    def accion_guardar():
        guardar_config(panel.leer_params())
        panel.notificar(f"Guardado en {ARCHIVO_CONFIG}")

    def accion_reiniciar():
        estado["cont"] = {"OK": 0, "D1": 0, "POD": 0, "D2": 0}
        panel.notificar("Contadores reiniciados a 0")

    panel = PanelControl({
        "banda": toggle_banda,
        "mascara": toggle_mascara,
        "guardar": accion_guardar,
        "reiniciar": accion_reiniciar,
    })

    cv2.namedWindow(V_CAM)
    ultimo_cfg = None

    while panel.abierto:
        ok, frame = cap.read()
        if not ok:
            break
        esp.leer()
        p = panel.leer_params()

        cfg = (p["ret1"] * 10, p["ret2"] * 10)
        if cfg != ultimo_cfg:
            esp.enviar(f"CFG,{cfg[0]},{cfg[1]}")
            ultimo_cfg = cfg

        dets, mask = detectar(frame, p)
        ids = seguidor.actualizar([d["centro"] for d in dets])

        h, w = frame.shape[:2]
        linea_px = int((w if EJE_MOVIMIENTO == 0 else h) * p["linea"] / 100)
        vista = frame.copy()

        for d, oid in zip(dets, ids):
            obj = seguidor.objs[oid]
            decision = decidir(d["pct"], d["diam_mm"], p)
            color = COLOR[decision] if d["completa"] else (150, 150, 150)

            cv2.drawContours(vista, [d["contorno"]], -1, color, 2)
            x, y, _, _ = d["bbox"]
            cv2.putText(vista, TEXTO[decision], (x, max(y - 8, 15)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2)
            cv2.putText(vista, f"{d['diam_mm']:.1f}mm  {d['pct'] * 100:.0f}% rojo",
                        (x, y + d["bbox"][3] + 16), cv2.FONT_HERSHEY_SIMPLEX, 0.45,
                        (255, 255, 255), 1)

            prev, act = obj["prev"][EJE_MOVIMIENTO], obj["pos"][EJE_MOVIMIENTO]
            cruzo = (prev < linea_px <= act) if SENTIDO == 1 else (act <= linea_px < prev)
            if cruzo and d["completa"] and not obj["decidido"]:
                obj["decidido"] = True
                estado["cont"][decision] += 1
                if decision in ("D1", "POD"):
                    esp.enviar("D1")   # Servo 1 retira No Maduras y Podridas
                elif decision == "D2":
                    esp.enviar("D2")   # Servo 2 retira Fuera de Tamano

        if EJE_MOVIMIENTO == 0:
            cv2.line(vista, (linea_px, 0), (linea_px, h), (255, 255, 0), 2)
        else:
            cv2.line(vista, (0, linea_px), (w, linea_px), (255, 255, 0), 2)

        # HUD
        cont = estado["cont"]
        banda = {None: "?", True: "ON", False: "OFF"}[esp.banda]
        hud = [
            f"ESP32: {'conectada' if esp.conectada else 'SIMULACION'}   Banda: {banda}",
            f"Pasan: {cont['OK']}  NoMad: {cont['D1']}  Podrida: {cont['POD']}  Tam: {cont['D2']}"
        ]
        for i, t in enumerate(hud):
            cv2.putText(vista, t, (10, 22 + i * 22), cv2.FONT_HERSHEY_SIMPLEX, 0.55,
                        (0, 0, 0), 3)
            cv2.putText(vista, t, (10, 22 + i * 22), cv2.FONT_HERSHEY_SIMPLEX, 0.55,
                        (255, 255, 255), 1)

        cv2.imshow(V_CAM, vista)
        if estado["ver_mask"]:
            cv2.imshow(V_MASK, mask)

        panel.actualizar()

        tecla = cv2.waitKey(1) & 0xFF
        if tecla in (27, ord("q")):
            break
        elif tecla == ord("b"):
            toggle_banda()
        elif tecla == ord("g"):
            accion_guardar()
        elif tecla == ord("r"):
            accion_reiniciar()
        elif tecla == ord("m"):
            toggle_mascara()

    panel.destruir()
    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()