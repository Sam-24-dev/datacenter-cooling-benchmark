# Conventional and predictive control for cooling a simulated data center

*[Versión en español](README.md) (primary documentation language)*

A reproducible testbed to compare two ways of controlling data center cooling on the same EnergyPlus plant: a rule-based controller (RBC) with feedback, and a controller that selects setpoints with a Transformer–GRU predictor, in Singapore and Guayaquil.

ESPOL · Research Methodology in Computing · Group 7 · 2026

> **Status on 2026-12-31.** The plant can be simulated, measured and controlled. The RBC, the supervisor and the evaluator are implemented and tested. **The dataset has 0 of 50 episodes, the predictor is not trained, and there is no controller comparison yet. No savings are claimed.**

## The question

How much does cooling energy change when a calibrated RBC is replaced by a controller with a single hybrid predictor? A change larger than ±1 % is considered relevant. Thermal exposure of the equipment and decision time are measured as well.

## How it works

```mermaid
flowchart LR
    E["Earth load<br/>and weather"] --> P["Plant<br/>EnergyPlus 23.1"]
    P -->|"measured hourly closings"| C{"Controller"}
    C --- R["RBC<br/>(implemented)"]
    C -.- H["Transformer–GRU<br/>(designed, not trained)"]
    C -->|"proposed setpoint"| S["Common supervisor<br/>ramps, limits, protection"]
    S -->|"every 15 min"| P
    P --> V["Evaluator<br/>energy, thermal, validity"]
```

Both controllers see the same signals and go through the same supervisor. Only the decision maker changes.

## Available results

| Result | Value | What it is |
|---|---|---|
| Condenser flow from 400 to 300 kg/s, Singapore | −0.962 % (−0.765 % without tower fan) | Measured in simulation, 48 h |
| Same change, Guayaquil | −0.949 % (−0.762 %) | Measured in simulation, 48 h |
| Time resolution | 4 steps per hour; with 1 step the contrast changes by 1.322 GJ against a 0.404 GJ limit | Measured in simulation |
| Earth load | 8,760 h, mean utilization 0.4963 | Descriptive |
| Weather | Singapore 27.95 °C and 81.51 %; Guayaquil 26.01 °C and 74.86 % | Descriptive |

The first result is the effect of changing **one fixed setpoint**, with the cooling tower outside the domain of its correlation. It is neither savings from a controller nor evidence that the hybrid is better. Numerical reliability for comparing strategies remains inconclusive. See the [limitations](docs/LIMITACIONES.md) (Spanish).

## Quick start

Git and Python 3.11 or later. No Docker, GPU, EnergyPlus or external data needed. The commands below get `main`.

```bash
git clone https://github.com/Sam-24-dev/datacenter-cooling-benchmark.git
cd datacenter-cooling-benchmark
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/verificar.py
```

On Windows use `py -m venv .venv` and `.\.venv\Scripts\python.exe`. On Ubuntu you may need `sudo apt install python3-venv`.

To reproduce **the version cited in a paper**, run `git switch --detach COMMIT` right after `cd`, with the full commit it cites. To **review a pull request before it is merged**, run `git fetch origin pull/1/head` and `git switch --detach FETCH_HEAD`, with its number instead of `1`. In both cases `git rev-parse HEAD` must print the expected commit.

The last command takes 4 to 8 minutes and must end with `0 FAIL, 0 ERROR`. `NOT_RUN` lines are checks that need the laboratory or another operating system, and each one says why. **Nothing starts a simulation when you clone, install or test.**

To watch the control loop right away: `.venv/bin/python examples/07_lazo_completo.py`.

## What can be reproduced

| Part | Status | What you need |
|---|---|---|
| Figures, energy table, dataset plan and tests | Reproducible and verified | This repository |
| Full input characterization from the original files | Reproducible and verified | Download the originals |
| Exact plant of the pilots and episode input folder | Reproducible and verified, byte by byte | Download the originals |
| Measuring the six pilots again from their engine output | Verified on a relocated copy of the evidence | Private laboratory evidence, not distributed |
| Repeating a simulation | Documented, not verified outside the laboratory | EnergyPlus 23.1.0 on Linux and your own container |
| Dataset, training and comparison | Pending | — |

Commands and expected output: [reproduction guide](docs/REPRODUCIBILIDAD.md) (Spanish).

## Where to go next

| You are | Start with |
|---|---|
| A researcher | [Protocol](docs/PROTOCOLO.md), [methodology](docs/METODOLOGIA.md), [results](results/README.md) |
| An engineer | [Architecture](docs/ARQUITECTURA.md), [source code](src/README.md), [examples](examples/README.md) |
| A reviewer | [Review guide](docs/GUIA_REVISION.md), [validation](docs/VALIDACION.md) |
| A contributor | [Contributing](CONTRIBUTING.md), [project status](docs/CHECKPOINT.md) |

## References, citation and license

References are listed in the [Spanish README](README.md#referencias). To cite this work, give the repository name, "Group 7, ESPOL", the date and the **exact commit** you used.

The repository **has no license yet**: being able to read it does not grant permission to reuse it. Third-party plants, traces and weather files are not included and keep their own terms. See the [third-party notices](THIRD_PARTY_NOTICES.md).
