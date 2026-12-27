within ;
model GravedadCuadrupleTanque
  "Caso dynamic-gravity-network/v1 johansson-quadruple-tank-p-minus.
   Ecuaciones escritas a mano, equivalentes a dynamic_gravity_network._transfers y _rates:
   estados masa M, energia sensible U = M cp (T - Tref) y trazador Z por tanque;
   h = M/(rho A); descarga libre q = a sqrt(2 g max(h, 0)) desde el nivel del donante;
   cada bomba impone k v y la reparte con gamma. Puertos:
     Pump1 -> Tank1 (g1), Pump1 -> Tank4 (1 - g1), Pump2 -> Tank2 (g2), Pump2 -> Tank3 (1 - g2),
     out1: Tank1 -> exterior, out2: Tank2 -> exterior, out3: Tank3 -> Tank1, out4: Tank4 -> Tank2."
  constant Real Tref = 273.15 "Referencia de la energia sensible [K]";
  parameter Real rho = 1000 "Densidad [kg/m3]";
  parameter Real cp = 4180 "Cp [J/(kg K)]";
  parameter Real g = 9.81 "Gravedad [m/s2]";
  parameter Real A[4] = {28e-4, 32e-4, 28e-4, 32e-4} "Seccion de cada tanque [m2]";
  parameter Real a[4] = {0.071e-4, 0.057e-4, 0.071e-4, 0.057e-4} "Area efectiva de out1..out4 [m2]";
  parameter Real Q1 = 9.99e-6 "Caudal de Pump1 [m3/s]";
  parameter Real Q2 = 1.005e-5 "Caudal de Pump2 [m3/s]";
  parameter Real g1 = 0.7 "Reparto de Pump1 hacia Tank1 [-]";
  parameter Real g2 = 0.6 "Reparto de Pump2 hacia Tank2 [-]";
  parameter Real T_src = 293.15 "Temperatura de la fuente Basin [K]";
  parameter Real z_src = 0 "Trazador de la fuente [-]";
  parameter Real h0[4] = {0.02, 0.18, 0.06, 0.004} "Nivel inicial [m]";
  parameter Real T0[4] = fill(293.15, 4) "Temperatura inicial [K]";
  parameter Real z0[4] = fill(0, 4) "Trazador inicial [-]";
  final parameter Real M0[4] = {rho*A[i]*h0[i] for i in 1:4};
  Real M[4](start = M0, each fixed = true) "Masa [kg]";
  Real U[4](start = {M0[i]*cp*(T0[i] - Tref) for i in 1:4}, each fixed = true) "Energia sensible [J]";
  Real Z[4](start = {M0[i]*z0[i] for i in 1:4}, each fixed = true) "Trazador [kg]";
  Real h[4] "Nivel [m]";
  Real T[4] "Temperatura [K]";
  Real z[4] "Fraccion de trazador [-]";
  Real qo[4] "Caudal volumetrico de out1..out4 [m3/s]";
  Real Eext(start = 0, fixed = true) "Energia neta que cruzo la frontera [J]";
  Real residuoEnergia "sum(U) - sum(U0) - Eext [J]";
protected
  Real es "cp (T_src - Tref) [J/kg]";
  Real e[4] "cp (T - Tref) [J/kg]";
equation
  es = cp*(T_src - Tref);
  for i in 1:4 loop
    h[i] = M[i]/(rho*A[i]);
    T[i] = Tref + U[i]/(M[i]*cp);
    z[i] = Z[i]/M[i];
    e[i] = cp*(T[i] - Tref);
    qo[i] = a[i]*sqrt(2*g*noEvent(max(h[i], 0)));
  end for;
  // Tank1: Pump1 (g1), out3 desde Tank3; sale out1
  der(M[1]) = rho*Q1*g1 + rho*qo[3] - rho*qo[1];
  der(U[1]) = rho*Q1*g1*es + rho*qo[3]*e[3] - rho*qo[1]*e[1];
  der(Z[1]) = rho*Q1*g1*z_src + rho*qo[3]*z[3] - rho*qo[1]*z[1];
  // Tank2: Pump2 (g2), out4 desde Tank4; sale out2
  der(M[2]) = rho*Q2*g2 + rho*qo[4] - rho*qo[2];
  der(U[2]) = rho*Q2*g2*es + rho*qo[4]*e[4] - rho*qo[2]*e[2];
  der(Z[2]) = rho*Q2*g2*z_src + rho*qo[4]*z[4] - rho*qo[2]*z[2];
  // Tank3: Pump2 (1 - g2); sale out3
  der(M[3]) = rho*Q2*(1 - g2) - rho*qo[3];
  der(U[3]) = rho*Q2*(1 - g2)*es - rho*qo[3]*e[3];
  der(Z[3]) = rho*Q2*(1 - g2)*z_src - rho*qo[3]*z[3];
  // Tank4: Pump1 (1 - g1); sale out4
  der(M[4]) = rho*Q1*(1 - g1) - rho*qo[4];
  der(U[4]) = rho*Q1*(1 - g1)*es - rho*qo[4]*e[4];
  der(Z[4]) = rho*Q1*(1 - g1)*z_src - rho*qo[4]*z[4];
  // Frontera: succion de las bombas y descargas out1, out2 al exterior
  der(Eext) = rho*(Q1 + Q2)*es - rho*qo[1]*e[1] - rho*qo[2]*e[2];
  residuoEnergia = sum(U) - sum({M0[i]*cp*(T0[i] - Tref) for i in 1:4}) - Eext;
end GravedadCuadrupleTanque;
