import numpy as np
import matplotlib.pyplot as plt
from dataclasses import dataclass
from enum import Enum
from typing import Dict, List, Tuple

np.random.seed(42)

# ============================================================
# 1. Layer Definitions
# ============================================================

class LayerType(Enum):
    PHY = "PHY"
    MAC = "MAC"
    NET = "NET"
    APP = "APP"


# ============================================================
# 2. Context Vector
# ============================================================

@dataclass
class ContextVector:
    timestamp: float
    residual_energy_pct: float
    rssi_dbm: float
    queue_length: int
    link_quality_pdr: float
    traffic_load_pkt_s: float
    channel_utilization: float
    hop_count: int


# ============================================================
# 3. Layer Intent
# ============================================================

@dataclass
class LayerIntent:
    layer: LayerType
    reliability_target: float
    max_latency_ms: float
    max_energy_mj: float
    priority: int
    adaptability: float


# ============================================================
# 4. Cross Layer Knobs
# ============================================================

@dataclass
class CrossLayerKnobs:
    tx_power_dbm: float
    duty_cycle: float
    routing_metric_weight: float
    congestion_window: int
    encryption_level: int
    retry_count: int


# ============================================================
# 5. PICLO Orchestrator
# ============================================================

class PICLOOrchestrator:

    def __init__(self,
                 sampling_period=1,
                 prediction_horizon=1,
                 w_energy=0.4,
                 w_delay=0.3,
                 w_reliability=0.3,
                 smoothing_alpha=0.3):

        self.sampling_period = sampling_period
        self.prediction_horizon = prediction_horizon

        self.weights = {
            "energy": w_energy,
            "delay": w_delay,
            "reliability": w_reliability
        }

        self.alpha = smoothing_alpha

        self.context_history: List[ContextVector] = []
        self.last_knobs = None


# ============================================================
# Context Prediction
# ============================================================

    def predict_context(self, ctx: ContextVector):

        if len(self.context_history) < 1:
            return ctx

        prev = self.context_history[-1]

        gamma = 0.5

        return ContextVector(
            timestamp=ctx.timestamp + 1,
            residual_energy_pct=np.clip(
                ctx.residual_energy_pct +
                gamma*(ctx.residual_energy_pct-prev.residual_energy_pct),0,100),

            rssi_dbm=ctx.rssi_dbm,

            queue_length=max(
                0,
                int(ctx.queue_length +
                gamma*(ctx.queue_length-prev.queue_length))
            ),

            link_quality_pdr=np.clip(ctx.link_quality_pdr,0,1),

            traffic_load_pkt_s=max(
                0,
                ctx.traffic_load_pkt_s +
                gamma*(ctx.traffic_load_pkt_s-prev.traffic_load_pkt_s)
            ),

            channel_utilization=np.clip(ctx.channel_utilization,0,1),

            hop_count=ctx.hop_count
        )


# ============================================================
# Layer Intent Generation
# ============================================================

    def compute_intents(self,pred):

        intents={}

        intents[LayerType.PHY]=LayerIntent(
            LayerType.PHY,
            reliability_target=0.99 if pred.link_quality_pdr<0.85 else 0.97,
            max_latency_ms=50,
            max_energy_mj=120,
            priority=6,
            adaptability=0.7
        )

        intents[LayerType.MAC]=LayerIntent(
            LayerType.MAC,
            reliability_target=0.96,
            max_latency_ms=150,
            max_energy_mj=150,
            priority=5,
            adaptability=0.8
        )

        intents[LayerType.NET]=LayerIntent(
            LayerType.NET,
            reliability_target=0.93,
            max_latency_ms=300,
            max_energy_mj=180,
            priority=5,
            adaptability=0.6
        )

        intents[LayerType.APP]=LayerIntent(
            LayerType.APP,
            reliability_target=0.90,
            max_latency_ms=500,
            max_energy_mj=220,
            priority=4,
            adaptability=0.5
        )

        return intents


# ============================================================
# Multi Objective Optimization
# ============================================================

    def optimize_knobs(self,pred,intents):

        energy_cost=(100-pred.residual_energy_pct)/100

        delay_cost=min(
            1,
            pred.traffic_load_pkt_s/10 +
            pred.queue_length/100
        )

        reliability_cost=1-pred.link_quality_pdr

        J=(self.weights["energy"]*energy_cost+
           self.weights["delay"]*delay_cost+
           self.weights["reliability"]*reliability_cost)


        base_power=-5+40*(intents[LayerType.PHY].reliability_target-0.9)

        if pred.residual_energy_pct<25:
            base_power-=5

        tx_power=np.clip(base_power,-15,15)


        duty=0.5*(1-0.5*energy_cost)

        if pred.traffic_load_pkt_s<0.5:
            duty*=0.7

        duty=np.clip(duty,0.1,1)


        routing_metric=np.clip(
            pred.link_quality_pdr-0.05*max(0,pred.hop_count-2),
            0,
            1
        )


        if pred.queue_length>60:
            cwnd=8
        elif pred.queue_length>30:
            cwnd=16
        else:
            cwnd=32


        stress=(pred.channel_utilization+pred.traffic_load_pkt_s/10)/2

        if stress>0.7:
            encryption=2
        elif stress>0.4:
            encryption=1
        else:
            encryption=0


        if pred.link_quality_pdr<0.8:
            retry=3
        elif pred.link_quality_pdr<0.9:
            retry=2
        else:
            retry=1


        return CrossLayerKnobs(
            tx_power,
            duty,
            routing_metric,
            cwnd,
            encryption,
            retry
        )


# ============================================================
# Control Smoothing
# ============================================================

    def smooth(self,knobs):

        if self.last_knobs is None:
            self.last_knobs=knobs
            return knobs

        a=self.alpha

        smoothed=CrossLayerKnobs(

            tx_power_dbm=a*knobs.tx_power_dbm+
            (1-a)*self.last_knobs.tx_power_dbm,

            duty_cycle=a*knobs.duty_cycle+
            (1-a)*self.last_knobs.duty_cycle,

            routing_metric_weight=a*knobs.routing_metric_weight+
            (1-a)*self.last_knobs.routing_metric_weight,

            congestion_window=int(round(
                a*knobs.congestion_window+
                (1-a)*self.last_knobs.congestion_window
            )),

            encryption_level=knobs.encryption_level,
            retry_count=knobs.retry_count
        )

        self.last_knobs=smoothed

        return smoothed


# ============================================================
# Step Execution
# ============================================================

    def step(self,ctx):

        self.context_history.append(ctx)

        pred=self.predict_context(ctx)

        intents=self.compute_intents(pred)

        knobs=self.optimize_knobs(pred,intents)

        knobs=self.smooth(knobs)

        return knobs


# ============================================================
# 6. Network Simulator
# ============================================================

def simulate_network(num_nodes=30, steps=500):

    energy = np.full(num_nodes, 100.0)
    queue = np.zeros(num_nodes)

    energy_ts = []
    latency_ts = []
    pdr_ts = []

    for t in range(steps):

        step_energy = []
        step_latency = []
        step_pdr = []

        # periodic traffic pattern
        base_traffic = 2 + 1.5 * np.sin(2 * np.pi * t / 144)

        for i in range(num_nodes):

            traffic = max(0, base_traffic + np.random.normal(0, 0.3))
            arrivals = np.random.poisson(traffic)

            service_rate = 2
            queue[i] = max(0, queue[i] + arrivals - service_rate)

            # energy decay
            energy[i] = max(0, energy[i] - 0.1)

            # link quality variation
            link_pdr = np.clip(
                0.9 + 0.06 * np.sin(t / 30) + np.random.normal(0, 0.02),
                0.7,
                0.99
            )

            # retry adaptation
            if link_pdr > 0.9:
                retry = 1
            elif link_pdr > 0.8:
                retry = 2
            else:
                retry = 3

            tx_power = 5
            duty_cycle = 0.5

            tx_energy = (10 + tx_power) * duty_cycle * retry

            packets_served = max(1, service_rate)

            energy_per_packet = tx_energy / packets_served

            latency = queue[i] * 2 + 5 * (1 + retry)

            effective_pdr = 1 - (1 - link_pdr) ** retry

            step_energy.append(energy_per_packet)
            step_latency.append(latency)
            step_pdr.append(effective_pdr)

        energy_ts.append(np.mean(step_energy))
        latency_ts.append(np.mean(step_latency))
        pdr_ts.append(np.mean(step_pdr))

    return (
        np.array(energy_ts),
        np.array(latency_ts),
        np.array(pdr_ts)
    )


# ==========================================================
# Plot Functions
# ==========================================================

def plot_energy(time, energy):

    plt.figure()

    plt.plot(time, energy, color="blue", linewidth=2)

    plt.xlabel("Time Step")
    plt.ylabel("Energy per Packet")
    plt.title("PICLO Energy per Packet vs Time")

    plt.grid(True)

    plt.savefig("piclo_energy.png", dpi=300)

    plt.show()


def plot_latency(time, latency):

    plt.figure()

    plt.plot(time, latency, color="orange", linewidth=2)

    plt.xlabel("Time Step")
    plt.ylabel("Latency (ms)")
    plt.title("PICLO Latency vs Time")

    plt.grid(True)

    plt.savefig("piclo_latency.png", dpi=300)

    plt.show()


def plot_pdr(time, pdr):

    plt.figure()

    plt.plot(time, pdr, color="green", linewidth=2)

    plt.xlabel("Time Step")
    plt.ylabel("Packet Delivery Ratio")
    plt.title("PICLO Packet Delivery Ratio vs Time")

    plt.ylim(0.7, 1.0)

    plt.grid(True)

    plt.savefig("piclo_pdr.png", dpi=300)

    plt.show()


def plot_latency_cdf(latency):

    sorted_latency = np.sort(latency)

    cdf = np.linspace(0, 1, len(sorted_latency))

    plt.figure()

    plt.plot(sorted_latency, cdf, color="red", linewidth=2)

    plt.xlabel("Latency (ms)")
    plt.ylabel("CDF")

    plt.title("PICLO Latency CDF")

    plt.grid(True)

    plt.savefig("piclo_latency_cdf.png", dpi=300)

    plt.show()


def plot_loss_cdf(pdr):

    loss_probability = 1 - pdr

    sorted_loss = np.sort(loss_probability)

    cdf = np.linspace(0, 1, len(sorted_loss))

    plt.figure()

    plt.plot(sorted_loss, cdf, color="purple", linewidth=2)

    plt.xlabel("Packet Loss Probability")
    plt.ylabel("CDF")

    plt.title("PICLO Loss Probability CDF")

    plt.grid(True)

    plt.savefig("piclo_loss_cdf.png", dpi=300)

    plt.show()


# ==========================================================
# Main
# ==========================================================

def main():

    energy_ts, latency_ts, pdr_ts = simulate_network()

    time = np.arange(len(energy_ts))

    print("===== PICLO Simulation Summary =====")
    print("Average Energy per Packet :", np.mean(energy_ts))
    print("Average Latency (ms)      :", np.mean(latency_ts))
    print("Average PDR               :", np.mean(pdr_ts))

    plot_energy(time, energy_ts)

    plot_latency(time, latency_ts)

    plot_pdr(time, pdr_ts)

    plot_latency_cdf(latency_ts)

    plot_loss_cdf(pdr_ts)


if __name__ == "__main__":
    main()