within ;
model PresionDosTanques
  "Caso dynamic-pressure-network/v1 two-tanks-pipe: tanque Low (gas a presion fija) y tanque
   High (atmosferico, elevado) unidos por leg1 (Low -> Mid) y leg2 (Mid -> High).
   Ecuaciones escritas a mano, equivalentes a dynamic_pressure_network:
     carga del tanque H = z_fondo + h + p_gas/(rho g), h = M/(rho A)       (_node_heads)
     tuberia H_origen - H_destino = k q|q| + r q                           (element_loss, n = 2)
     balance de la union sin inventario: q_leg1 = q_leg2                   (solve_hydraulics)
     la carga de la union H_Mid y los caudales son incognitas algebraicas: DAE de indice 1
     que omc resuelve con su propio sistema no lineal (nuestro solver la reduce con Newton);
     transporte por donante: la union toma las propiedades de su entrada (_transport)."
  constant Real Tref = 273.15 "Referencia de la energia sensible [K]";
  parameter Real rho = 1000 "Densidad [kg/m3]";
  parameter Real cp = 4180 "Cp [J/(kg K)]";
  parameter Real g = 9.81 "Gravedad [m/s2]";
  parameter Real A[2] = {1.5, 0.8} "Seccion de Low, High [m2]";
  parameter Real zb[2] = {0, 3} "Cota del fondo [m]";
  parameter Real pg[2] = {1.2e5, 101325} "Presion fija del gas [Pa]";
  parameter Real k1 = 1e4 "leg1: coeficiente cuadratico [s2/m5]";
  parameter Real r1 = 200 "leg1: coeficiente lineal [s/m2]";
  parameter Real k2 = 2e4 "leg2: coeficiente cuadratico [s2/m5]";
  parameter Real r2 = 300 "leg2: coeficiente lineal [s/m2]";
  parameter Real zJ = 0.5 "Cota de la union Mid [m]";
  parameter Real h0[2] = {4, 1} "Nivel inicial [m]";
  parameter Real T0[2] = {293.15, 333.15} "Temperatura inicial [K]";
  parameter Real z0[2] = {0, 1} "Trazador inicial [-]";
  parameter Real q_guess = 0.01 "Valor de arranque del Newton de omc [m3/s]";
  final parameter Real M0[2] = {rho*A[i]*h0[i] for i in 1:2};
  Real M[2](start = M0, each fixed = true) "Masa [kg]";
  Real U[2](start = {M0[i]*cp*(T0[i] - Tref) for i in 1:2}, each fixed = true) "Energia sensible [J]";
  Real Z[2](start = {M0[i]*z0[i] for i in 1:2}, each fixed = true) "Trazador [kg]";
  Real h[2] "Nivel [m]";
  Real T[2] "Temperatura [K]";
  Real z[2] "Fraccion de trazador [-]";
  Real H[2] "Carga piezometrica de los tanques [m]";
  Real HJ "Carga de la union Mid [m] (algebraica)";
  Real q1(start = q_guess) "Caudal de leg1, Low -> Mid [m3/s] (algebraico)";
  Real q2(start = q_guess) "Caudal de leg2, Mid -> High [m3/s] (algebraico)";
  Real pJ "Presion en la union [Pa]";
  Real residuoEnergia "sum(U) - sum(U0) [J] (sistema cerrado)";
protected
  Real e[2] "cp (T - Tref) [J/kg]";
  Real eJ "Energia especifica de la union (de su entrada) [J/kg]";
  Real zJm "Trazador de la union [-]";
  Real F1[3] "Flujo de leg1 en sentido Low -> Mid: masa, energia, trazador";
  Real F2[3] "Flujo de leg2 en sentido Mid -> High";
equation
  for i in 1:2 loop
    h[i] = M[i]/(rho*A[i]);
    T[i] = Tref + U[i]/(M[i]*cp);
    z[i] = Z[i]/M[i];
    e[i] = cp*(T[i] - Tref);
    H[i] = zb[i] + h[i] + pg[i]/(rho*g);
  end for;
  // Leyes de los elementos y balance de la union (parte algebraica)
  H[1] - HJ = k1*q1*noEvent(abs(q1)) + r1*q1;
  HJ - H[2] = k2*q2*noEvent(abs(q2)) + r2*q2;
  q1 = q2;
  pJ = rho*g*(HJ - zJ);
  // Mezcla en la union: toma las propiedades del puerto que entra
  eJ = noEvent(if q1 >= 0 then e[1] else e[2]);
  zJm = noEvent(if q1 >= 0 then z[1] else z[2]);
  F1 = rho*q1*noEvent(if q1 >= 0 then {1, e[1], z[1]} else {1, eJ, zJm});
  F2 = rho*q2*noEvent(if q2 >= 0 then {1, eJ, zJm} else {1, e[2], z[2]});
  der(M[1]) = -F1[1];
  der(U[1]) = -F1[2];
  der(Z[1]) = -F1[3];
  der(M[2]) = F2[1];
  der(U[2]) = F2[2];
  der(Z[2]) = F2[3];
  residuoEnergia = sum(U) - sum({M0[i]*cp*(T0[i] - Tref) for i in 1:2});
end PresionDosTanques;
