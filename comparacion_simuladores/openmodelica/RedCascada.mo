within ;
model RedCascada
  "Caso dynamic-network/v1 analytical-cascade: alimentación -> A -> B -> C -> salida.
   Ecuaciones escritas a mano, una por puerto, equivalentes a dynamic_network._rates:
   estados masa M, energía sensible U = M cp (T - Tref) y masa de trazador Z por inventario;
   cada puerto transporta (w, w cp (T_donante - Tref), w z_donante)."
  constant Real Tref = 273.15 "Temperatura de referencia de la energía sensible [K]";
  parameter Real cp = 4180 "Cp común del líquido [J/(kg K)]";
  parameter Real w = 1.0 "Caudal impuesto de cada puerto [kg/s]";
  parameter Real T_feed = 338.15 "Temperatura de la alimentación [K]";
  parameter Real z_feed = 1.0 "Fracción másica de trazador de la alimentación [-]";
  parameter Real M0[3] = {100, 100, 100} "Masa inicial de A, B, C [kg]";
  parameter Real T0[3] = {298.15, 298.15, 298.15} "Temperatura inicial [K]";
  parameter Real z0[3] = {0, 0, 0} "Fracción inicial de trazador [-]";
  Real M[3](start = M0, each fixed = true) "Masa de A, B, C [kg]";
  Real U[3](start = {M0[i]*cp*(T0[i] - Tref) for i in 1:3}, each fixed = true) "Energía sensible [J]";
  Real Z[3](start = {M0[i]*z0[i] for i in 1:3}, each fixed = true) "Masa de trazador [kg]";
  Real T[3] "Temperatura [K]";
  Real z[3] "Fracción de trazador [-]";
  Real Eext(start = 0, fixed = true) "Energía neta acumulada que cruzó la frontera [J]";
  Real residuoEnergia "U_total - U_total(0) - Eext [J]";
equation
  for i in 1:3 loop
    T[i] = Tref + U[i]/(M[i]*cp);
    z[i] = Z[i]/M[i];
  end for;
  // Puertos feed_A, A_B, B_C, C_out (masa, energía, trazador)
  der(M[1]) = w - w;
  der(U[1]) = w*cp*(T_feed - Tref) - w*cp*(T[1] - Tref);
  der(Z[1]) = w*z_feed - w*z[1];
  der(M[2]) = w - w;
  der(U[2]) = w*cp*(T[1] - Tref) - w*cp*(T[2] - Tref);
  der(Z[2]) = w*z[1] - w*z[2];
  der(M[3]) = w - w;
  der(U[3]) = w*cp*(T[2] - Tref) - w*cp*(T[3] - Tref);
  der(Z[3]) = w*z[2] - w*z[3];
  der(Eext) = w*cp*(T_feed - Tref) - w*cp*(T[3] - Tref);
  residuoEnergia = sum(U) - sum({M0[i]*cp*(T0[i] - Tref) for i in 1:3}) - Eext;
end RedCascada;
