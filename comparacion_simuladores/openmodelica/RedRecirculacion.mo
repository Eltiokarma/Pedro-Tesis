within ;
model RedRecirculacion
  "Caso dynamic-network/v1 analytical-recirculation: anillo A <-> B con contacto térmico UA,
   parada de ambos caudales en t_parada y reinicio en t_reinicio (eventos de tiempo).
   Ecuaciones escritas a mano, equivalentes a dynamic_network._rates."
  constant Real Tref = 273.15 "Temperatura de referencia [K]";
  parameter Real cp = 4180 "Cp común [J/(kg K)]";
  parameter Real w_nominal = 1.0 "Caudal de A_B y B_A antes de la parada y tras el reinicio [kg/s]";
  parameter Real w_parado = 0.0 "Caudal durante la parada [kg/s]";
  parameter Real t_parada = 100 "Evento 1 [s]";
  parameter Real t_reinicio = 200 "Evento 2 [s]";
  parameter Real UA = 200 "Conductancia del heat_link 'contact' [W/K]";
  parameter Real M0[2] = {100, 50} "Masa inicial de A, B [kg]";
  parameter Real T0[2] = {338.15, 298.15} "Temperatura inicial [K]";
  parameter Real z0[2] = {1, 0} "Fracción inicial de trazador [-]";
  Real M[2](start = M0, each fixed = true);
  Real U[2](start = {M0[i]*cp*(T0[i] - Tref) for i in 1:2}, each fixed = true);
  Real Z[2](start = {M0[i]*z0[i] for i in 1:2}, each fixed = true);
  Real T[2];
  Real z[2];
  Real w "Caudal impuesto (continuo por la derecha) [kg/s]";
  Real Q "Calor de A hacia B por el contacto [W]";
  Real residuoEnergia "Sistema cerrado: U_total - U_total(0) [J]";
equation
  w = if time < t_parada then w_nominal elseif time < t_reinicio then w_parado else w_nominal;
  for i in 1:2 loop
    T[i] = Tref + U[i]/(M[i]*cp);
    z[i] = Z[i]/M[i];
  end for;
  Q = UA*(T[1] - T[2]);
  // Puertos A_B (donante A) y B_A (donante B)
  der(M[1]) = w - w;
  der(U[1]) = w*cp*(T[2] - Tref) - w*cp*(T[1] - Tref) - Q;
  der(Z[1]) = w*z[2] - w*z[1];
  der(M[2]) = w - w;
  der(U[2]) = w*cp*(T[1] - Tref) - w*cp*(T[2] - Tref) + Q;
  der(Z[2]) = w*z[1] - w*z[2];
  residuoEnergia = sum(U) - sum({M0[i]*cp*(T0[i] - Tref) for i in 1:2});
end RedRecirculacion;
