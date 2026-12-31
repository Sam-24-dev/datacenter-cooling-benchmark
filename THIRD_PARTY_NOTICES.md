# Avisos de terceros

Material ajeno que contiene este repositorio y las condiciones que lo acompañan. El resto del código lo escribió el Grupo 7.

## EnergyPlus

| | |
|---|---|
| Qué se incluye | Los 27 coeficientes de la correlación de torre YorkCalc, en `src/g7/dominio.py`. Textos literales de avisos del motor, en `src/g7/transferencia.py` y en las pruebas, para reconocerlos |
| Origen | EnergyPlus 23.1.0, commit `87ed9199d49e60b2e95f3927ed372ffb57ba9417`, archivo `src/EnergyPlus/CondenserLoopTowers.cc` |
| Cambios | Los coeficientes se copiaron, con el mismo orden y valor, a una tupla de Python |
| Qué no se incluye | El programa, su biblioteca, sus archivos de datos ni su código |

Este proyecto no está avalado por los autores de EnergyPlus ni por el Departamento de Energía de los Estados Unidos. El nombre se usa solo para identificar el programa.

Licencia original, [según el commit indicado](https://github.com/NREL/EnergyPlus/blob/87ed9199d49e60b2e95f3927ed372ffb57ba9417/LICENSE.txt):

```text
EnergyPlus, Copyright (c) 1996-2023, The Board of Trustees of the University of Illinois, The Regents of the University of California, through Lawrence Berkeley National Laboratory (subject to receipt of any required approvals from the U.S. Dept. of Energy), Oak Ridge National Laboratory, managed by UT-Battelle, Alliance for Sustainable Energy, LLC, and other contributors. All rights reserved.

NOTICE: This Software was developed under funding from the U.S. Department of Energy and the U.S. Government consequently retains certain rights. As such, the U.S. Government has been granted for itself and others acting on its behalf a paid-up, nonexclusive, irrevocable, worldwide license in the Software to reproduce, distribute copies to the public, prepare derivative works, and perform publicly and display publicly, and to permit others to do so.

Redistribution and use in source and binary forms, with or without modification, are permitted provided that the following conditions are met:

(1) Redistributions of source code must retain the above copyright notice, this list of conditions and the following disclaimer.

(2) Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the following disclaimer in the documentation and/or other materials provided with the distribution.

(3) Neither the name of the University of California, Lawrence Berkeley National Laboratory, the University of Illinois, U.S. Dept. of Energy nor the names of its contributors may be used to endorse or promote products derived from this software without specific prior written permission.

(4) Use of EnergyPlus(TM) Name. If Licensee (i) distributes the software in stand-alone form without changes from the version obtained under this License, or (ii) Licensee makes a reference solely to the software portion of its product, Licensee must refer to the software as "EnergyPlus version X" software, where "X" is the version number Licensee obtained under this License and may not use a different name for the software. Except as specifically required in this Section (4), Licensee shall not use in a company name, a product name, in advertising, publicity, or other promotional activities any name, trade name, trademark, logo, or other designation of "EnergyPlus", "E+", "e+" or confusingly similar designation, without the U.S. Department of Energy's prior written consent.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```

## Materiales que se citan y no se incluyen

La planta de Xiao–You, la traza Earth y los archivos climáticos de Climate.OneBuilding no están en este repositorio. Sus condiciones se describen en [data/README.md](data/README.md#condiciones-de-uso).

NumPy y Matplotlib se instalan aparte, cada uno con su licencia.
