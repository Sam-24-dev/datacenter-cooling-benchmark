"""Lo comun de los ejemplos: acceso al codigo real, una hora inventada y una planta de juguete. NADA de aqui es una medicion."""
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
G7 = RAIZ / 'src/g7'
sys.path.insert(0, str(G7))
AVISO = 'DATOS SINTETICOS: ilustran la logica del codigo, no miden ninguna planta.'
U = json.loads((G7 / 'umbrales.json').read_bytes())
INICIAL = [900, 400, 11, 5.6]       # aire kg/s, condensacion kg/s, suministro C, agua C


def hora(**cambios):
    """Cierre horario inventado, con todo en zona tranquila salvo lo que se cambie."""
    return dict(dict(zone=25.0, inlet=22.0, rh_inlet=44.0, dew=9.0, supply=11.1, set_air=11.0, cond_in=29.0, cond_out=37.0,
                     outdoor=30.0, wetbulb=26.0, secondary_W=40000.0, cpu_W=7.5e6), **cambios)


def texto(consigna):
    aire, cond, sumin, agua = consigna
    return f'{aire:6.0f} {cond:6.0f} {sumin:6.2f} {agua:6.2f}'


class PlantaDeJuguete:
    """Balance de una sola temperatura, con numeros elegidos para que se vea el control. No es EnergyPlus ni la planta del estudio."""

    def __init__(self, zona=26.0):
        self.zona = zona
        self.aplicada = list(INICIAL)

    def avanzar(self, accion, calor_kW):
        """Un paso de 15 min: aplica la accion como el programa de consignas de la planta y devuelve lo que se mediria."""
        import trayectoria as tr
        if accion is not None:
            self.aplicada = [tr.aplicar(j, x, a) for j, (x, a) in enumerate(zip(self.aplicada, accion))]
        if self.zona > 30:      # la proteccion propia de la planta manda sobre cualquier consigna
            self.aplicada = [2000, 5000, 10, 5.6]
        aire, cond, sumin, _ = self.aplicada
        self.zona += 0.35 * (sumin + calor_kW / aire - self.zona)       # tiende a suministro + calor / (caudal x cp)
        return dict(zone=self.zona, zona_max=self.zona, inlet=sumin + 0.45 * (self.zona - sumin), rh_inlet=44.0, dew=9.0,
                    supply=sumin + 0.1, cond_in=29.0, cond_out=29.0 + 1.25 * calor_kW / cond / 4.186, outdoor=30.0, wetbulb=26.0,
                    secondary=40000.0 * 900, cpu=calor_kW * 1000 * 900)
