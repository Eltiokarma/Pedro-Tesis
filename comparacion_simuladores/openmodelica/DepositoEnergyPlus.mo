within ;
model DepositoEnergyPlus
  "Caso dynamic-network/v1 energyplus-mixed-tank: un depósito mezclado con alimentación,
   salida y pérdida al ambiente UA (T - T_amb). Parámetros publicados de la prueba
   WaterThermalTank_CalcTempIntegral de EnergyPlus v24.2.0 (ver dynamic_network_examples.py).
   Ecuaciones escritas a mano, equivalentes a dynamic_network._rates."
  constant Real Tref = 273.15 "Temperatura de referencia [K]";
  parameter Real cp = 4183.9 "Cp [J/(kg K)]";
  parameter Real w = 0.06761 "Caudal de feed_tank y tank_out [kg/s]";
  parameter Real T_feed = 287.59 "Temperatura de la alimentación [K]";
  parameter Real UA_amb = 5.0 "Conductancia al ambiente [W/K]";
  parameter Real T_amb = 292.87 "Temperatura ambiente [K]";
  parameter Real P = 0 "Potencia de calentamiento [W]";
  parameter Real M0 = 148.67 "Masa inicial [kg]";
  parameter Real T0 = 330.37 "Temperatura inicial [K]";
  Real M(start = M0, fixed = true);
  Real U(start = M0*cp*(T0 - Tref), fixed = true);
  Real Z(start = 0, fixed = true) "Trazador (alimentación sin trazador)";
  Real T;
  Real z "Fracción de trazador [-]";
  Real Eext(start = 0, fixed = true) "Energía neta acumulada por la frontera [J]";
  Real residuoEnergia;
equation
  T = Tref + U/(M*cp);
  z = Z/M;
  der(M) = w - w;
  der(U) = w*cp*(T_feed - Tref) - w*cp*(T - Tref) + P - UA_amb*(T - T_amb);
  der(Z) = w*0 - w*z;
  der(Eext) = w*cp*(T_feed - Tref) - w*cp*(T - Tref) + P - UA_amb*(T - T_amb);
  residuoEnergia = U - M0*cp*(T0 - Tref) - Eext;
end DepositoEnergyPlus;
