📌 Overview

PICLO (Predictive Intent-Driven Cross-Layer Orchestration) is a cross-layer IoT framework intended to coordinate protocol-layer decisions using compact layer intents and predicted network context. Its objective is to balance energy consumption, packet delay, and communication reliability while retaining modularity between protocol layers.

The framework considers four protocol layers:

- PHY: Physical-layer link quality and transmission-power requirements.
- MAC: Channel access, duty cycling, congestion-window, and retransmission behaviour.
- NET: Routing quality and hop-related considerations.
- APP: Application-level reliability, latency, and energy requirements.

Each layer expresses operational requirements through an intent object. A lightweight orchestrator combines the observed context, predicted context, and layer intents to derive cross-layer configuration parameters. Exponential smoothing is used to reduce abrupt configuration changes.

> Implementation scope: This repository contains the supplied `piclo.py` prototype. The script includes a `PICLOOrchestrator` implementation and a separate simplified network simulation. The current `simulate_network()` function does not call `PICLOOrchestrator.step()`. Consequently, the network metrics and plots produced by the current script are not a complete end-to-end evaluation of the orchestrator described in the paper.

🏗️ Architecture

The conceptual PICLO workflow is:

```mermaid
flowchart TD
    A[Observe node and network context] --> B[Predict short-term context]
    B --> C[Generate PHY, MAC, NET and APP intents]
    C --> D[Aggregate layer intents]
    D --> E[Evaluate cross-layer objectives and constraints]
    E --> F[Derive configuration parameters]
    F --> G[Apply exponential smoothing]
    G --> H[Apply updated configuration]
    H --> A
```

The conceptual design uses a compact context vector:

\[
c_i(t) = [E_i(t),R_i(t),Q_i(t),P_i(t),T_i(t),U_i(t),H_i(t)]
\]

where the entries represent residual energy, received signal strength, queue length, packet delivery ratio, traffic load, channel utilization, and hop count.

A delta-based predictor estimates the near-future context:

\[
\hat{c}_i(t+\Delta)=c_i(t)+\gamma(c_i(t)-c_i(t-1))
\]

The paper formulates a weighted objective over energy, delay, and reliability costs:

\[
J(x)=w_EC_E+w_DC_D+w_RC_R
\]

\[
w_E+w_D+w_R=1
\]

The selected configuration is smoothed to limit abrupt changes:

\[
x(t)=\alpha x^*(t)+(1-\alpha)x(t-1)
\]

These equations describe the framework in the accompanying research manuscript. The uploaded Python script implements a lightweight prototype of parts of this workflow; see Implementation Status and Limitations.

📁 What is in this repository

The supplied implementation currently consists of:

| File | Description |
|---|---|
| `piclo.py` | PICLO data structures, orchestrator prototype, simplified network simulation, summary output, and plotting functions. |
| `README.md` | Project description and usage instructions. |

The script generates these figures in its working directory:

| Output file | Description |
|---|---|
| `piclo_energy.png` | Energy-per-packet proxy over simulation steps. |
| `piclo_latency.png` | Latency proxy over simulation steps. |
| `piclo_pdr.png` | Effective packet delivery ratio over simulation steps. |
| `piclo_latency_cdf.png` | Cumulative distribution of the simulated latency proxy. |
| `piclo_loss_cdf.png` | Cumulative distribution of packet-loss probability. |

⚙️ Requirements

- Python 3.8 or newer (Python 3.10 is also suitable).
- NumPy.
- Matplotlib.

The supplied script uses only NumPy and Matplotlib as external Python packages. The `dataclasses`, `enum`, and `typing` modules are part of the Python standard library in supported Python versions.

💻 Installation

1. Clone the Repository

Replace the placeholders with your GitHub account and repository name:

```bash
git clone https://github.com/<YOUR-USERNAME>/<YOUR-REPOSITORY>.git
cd <YOUR-REPOSITORY>
```

2. Create and Activate a Virtual Environment

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Linux/macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

3. Install Dependencies

```bash
python -m pip install --upgrade pip
python -m pip install numpy matplotlib
```

For repeatable installations, record the tested package versions in a `requirements.txt` file after verifying them in your environment.

🚀 Run the Simulation

From the repository root, run:

```bash
python piclo.py
```

The script uses the following default simulation parameters:

| Parameter | Value |
|---|---:|
| Number of nodes | 30 |
| Simulation steps | 500 |
| Random seed | 42 |
| Base traffic component | 2 packets per step |
| Traffic amplitude | 1.5 |
| Queue service rate | 2 packets per step |
| Link PDR model | Time-varying sinusoid plus Gaussian noise |

At completion, the script prints a summary and saves five PNG plots in the current working directory. Matplotlib may also attempt to open plot windows, depending on the execution environment.

Example Output from the Supplied Script

A run of the uploaded `piclo.py` produced the following output:

```text
===== PICLO Simulation Summary =====
Average Energy per Packet : 5.41875
Average Latency (ms)      : 98.7358
Average PDR               : 0.958133
```

These values are a smoke-test result from the supplied script with its default seed and parameters. They are not presented as the manuscript's 50-run aggregate results and may vary with dependency versions or changes to the code.

🧩 Implementation Status and Limitations

The following distinction between the manuscript and the uploaded code is important for reproducibility.

Present in `piclo.py`

- `LayerType` definitions for PHY, MAC, NET, and APP.
- `ContextVector` and `LayerIntent` data classes.
- `CrossLayerKnobs` configuration data class.
- `PICLOOrchestrator` with a delta-based context predictor.
- Per-layer intent generation using predefined targets.
- Heuristic selection of transmission power, duty cycle, routing metric weight, congestion window, encryption-level indicator, and retry count.
- Exponential smoothing of selected configuration values.
- A separate 30-node, 500-step synthetic network simulation.
- Time-series plots and latency/loss CDF plots.

Not Yet Connected or Fully Implemented in the Supplied Script

- The `simulate_network()` loop does not invoke `PICLOOrchestrator.step()`. The orchestration class and the network simulation therefore run as separate pieces of code.
- The weighted objective `J` is calculated inside `optimize_knobs()`, but the current implementation does not use it to search candidate configurations or select an `argmin` solution. The parameter values are assigned using heuristic rules.
- The current simulation uses fixed transmission-power and duty-cycle values and adapts retries from link PDR. It does not apply the orchestrator's returned configuration to each simulated node.
- The script does not implement separate traditional-layered and static-cross-layer baseline simulations.
- The `encryption_level` field is a configuration indicator only; the script does not perform cryptographic encryption.
- Routing metric weight and hop count are represented in the prototype, but there is no multi-hop routing or packet-forwarding implementation in the supplied script.
- The uploaded code does not include an NS-3 project or executable NS-3 validation setup.
- The script runs one seeded simulation by default; it does not perform the manuscript's 50 independent simulation runs or compute confidence intervals across runs.

The manuscript describes a broader evaluation with 30 nodes, 500 simulation steps, and 50 simulation runs. It reports average values of approximately 5.8 arbitrary energy units per packet, 110 ms latency, 0.96 PDR, and 0.041 packet-loss probability.

Those are manuscript-reported results, not outputs reproduced by the current single-file script. The manuscript also describes a separate simplified NS-3 validation; no NS-3 source files are included in the supplied code attachment.

📊 Evaluation Metrics

The supplied simulation records three time-series metrics:

- Energy per packet proxy: Calculated from the simplified transmission-power, duty-cycle, retry, and packet-service assumptions in the simulation.
- Latency proxy: Calculated from queue backlog and retry count.
- Effective PDR: Estimated from link PDR and the retry count using the model in the script.

These are simulation quantities, not measurements from physical IoT hardware or a deployed wireless testbed. The energy value is in model-specific arbitrary units; it should not be interpreted as measured joules or millijoules.

🔐 Security Considerations

The manuscript notes that cross-layer intent exchange can create security risks, including malicious manipulation of intent information. It discusses lightweight authentication of intent messages and anomaly detection as possible mitigations.

The supplied `piclo.py` is a simulation prototype. It does not implement authenticated intent exchange, cryptographic protection, or a production security mechanism.

A deployed implementation would need authentication, integrity protection, authorization, input validation, and safeguards against malicious or malformed cross-layer intents.

🔬 Suggested Next Development Steps

To make the implementation a closer executable representation of the full PICLO framework, future code changes could:

1. Connect each node's simulation loop to `PICLOOrchestrator.step()`.
2. Apply the returned `CrossLayerKnobs` to transmission, MAC, retry, and routing behaviour in the simulation.
3. Implement a finite candidate-configuration search that actually minimizes the weighted objective subject to the constraints.
4. Add independent traditional-layered and static-cross-layer baselines.
5. Run 50 independent seeds and report means, standard deviations, and confidence intervals.
6. Add tests for prediction, intent generation, optimization constraints, smoothing, and reproducibility.
7. Develop and document an NS-3 validation project separately if that experiment is to be reproduced.

📚 Research Manuscript

Title: PICLO: Predictive Intent-Driven Cross-Layer Optimization for Energy-Efficient and Reliable IoT Networks

Refer to the accompanying research manuscript for the conceptual framework, mathematical formulation, simulation assumptions, NS-3 validation discussion, and broader research directions.

Confirm the final bibliographic metadata (publication year, volume, pages, and DOI) before adding a formal citation; the supplied PDF contains placeholder or inconsistent publication metadata.

🤝 Contributions

Contributions that improve reproducibility, connect the orchestrator to the network simulation, add baseline comparisons, or strengthen tests are welcome.

Please document the assumptions and configuration used for any new results.
