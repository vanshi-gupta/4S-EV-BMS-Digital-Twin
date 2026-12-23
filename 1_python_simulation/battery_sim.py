import numpy as np
import matplotlib.pyplot as plt

# --- 1. 4S Lithium-Ion Battery Pack Parameters ---
num_cells = 4
capacity_ah = 2.5                 # 2500 mAh per cell
initial_soc = np.array([0.98, 0.96, 0.99, 0.95])  # Slight initial imbalance
r_internal = np.array([0.05, 0.05, 0.08, 0.05])   # Cell 3 has higher resistance (degraded)

# Thermal parameters
ambient_temp = 25.0               # °C
cell_temps = np.full(num_cells, ambient_temp)
thermal_mass = 45.0               # J/°C per 18650 cell
cooling_coeff = 0.08              # W/°C natural convection

# BMS Safety Thresholds
uvp_limit = 3.0                   # Under-Voltage Protection (V)
otp_limit = 60.0                  # Over-Temperature Protection (°C)
balance_threshold = 0.03          # Passive balancing kicks in above 30 mV delta

# --- 2. Simulation Setup (60 Minutes) ---
dt = 1.0                          # 1-second time step
total_seconds = 3600
time_mins = np.arange(total_seconds) / 60.0

# Dynamic EV Load Profile (Amperes): Cruise + Acceleration bursts
load_current = np.full(total_seconds, 2.0)
load_current[600:900] = 6.5       # Highway overtake (10-15 min)
load_current[1800:2100] = 8.0     # Steep hill climb (30-35 min)

# Arrays to log telemetry
voltages_log = np.zeros((total_seconds, num_cells))
temps_log = np.zeros((total_seconds, num_cells))
soc = initial_soc.copy()
fault_status = "NORMAL"

# --- 3. Main Physics & BMS Loop ---
for t in range(total_seconds):
    I = load_current[t] if fault_status == "NORMAL" else 0.0
    
    # Open-Circuit Voltage (OCV) approximation (3.2V at 0% SoC to 4.2V at 100%)
    ocv = 3.2 + (1.0 * soc)
    v_terminal = ocv - (I * r_internal)
    
    # BMS Protection Check
    if np.any(v_terminal <= uvp_limit):
        fault_status = "UVP_CUTOFF"
        I = 0.0
        v_terminal = ocv
    elif np.any(cell_temps >= otp_limit):
        fault_status = "OTP_CUTOFF"
        I = 0.0
        v_terminal = ocv

    # Passive Cell Balancing (bleed highest cell if spread > 30mV)
    v_spread = np.max(v_terminal) - np.min(v_terminal)
    balance_current = np.zeros(num_cells)
    if v_spread > balance_threshold and fault_status == "NORMAL":
        highest_idx = np.argmax(v_terminal)
        balance_current[highest_idx] = 0.05  # 50 mA bleed resistor

    # Update SoC (Coulomb Counting)
    soc -= ((I + balance_current) * dt) / (capacity_ah * 3600.0)
    soc = np.clip(soc, 0.0, 1.0)

    # Update Temperature (I²R Heating - Ambient Cooling)
    heat_gen = ((I + balance_current) ** 2) * r_internal
    heat_loss = cooling_coeff * (cell_temps - ambient_temp)
    cell_temps += ((heat_gen - heat_loss) / thermal_mass) * dt

    voltages_log[t] = v_terminal
    temps_log[t] = cell_temps

print(f"Simulation Complete | Final BMS Status: {fault_status}")
print(f"Final Cell Voltages: {np.round(voltages_log[-1], 3)} V")
print(f"Peak Cell Temperature: {np.max(temps_log):.2f} °C")

# --- 4. Plot & Save Results ---
fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 7), sharex=True)

for i in range(num_cells):
    ax1.plot(time_mins, voltages_log[:, i], label=f"Cell {i+1} (R={r_internal[i]}Ω)")
ax1.axhline(uvp_limit, color='red', linestyle='--', label='UVP Cutoff (3.0V)')
ax1.set_ylabel("Terminal Voltage (V)")
ax1.set_title("4S EV BMS Digital Twin — Cell Voltage & Thermal Response")
ax1.legend(loc="upper right")
ax1.grid(True, alpha=0.3)

for i in range(num_cells):
    ax2.plot(time_mins, temps_log[:, i], label=f"Cell {i+1} Temp")
ax2.axhline(otp_limit, color='red', linestyle='--', label='OTP Cutoff (60°C)')
ax2.set_xlabel("Time (Minutes)")
ax2.set_ylabel("Temperature (°C)")
ax2.legend(loc="upper left")
ax2.grid(True, alpha=0.3)

plt.tight_layout()
plt.savefig("bms_simulation_results.png", dpi=300)
plt.show()
