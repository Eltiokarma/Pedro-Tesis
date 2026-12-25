within ;
model PresionPlantaEventos
  "Caso dynamic-pressure-network/v1 events-plant.
   Sump -P1-> J1 -V1-> J2 -fill-> TK -drain-> J3 -V2-> J4 -V3-> Drain.
   TK: tanque con colchon de gas cerrado, p V^n = cte. Ecuaciones escritas a mano,
   equivalentes a dynamic_pressure_network (element_loss, gas_pressure, _transport, _rates):
     tuberia  H_o - H_d = k q|q| + r q
     valvula  H_o - H_d = K q|q|/a^2,  K = (1e5/(1000 g)) (3600/Kv)^2;  a = 0: q = 0
              (escrita a^2 (H_o - H_d) = K q|q|: omc evalua la rama inactiva y K/a^2 con a = 0 falla)
     bomba    H_d - H_o = H0 s^2 - kp q|q|;  s = 0: q = 0 (retencion ideal bloqueada)
     uniones sin inventario: suma de caudales nula; cargas y caudales algebraicos.
   Con V2 y V3 cerradas la carga de J4 queda indeterminada (nuestro solver la informa
   como None); aqui se fija H_J4 = H_J3 solo para cerrar el sistema y no se compara.
   La rama de la bomba se escribe para q >= 0 con s > 0: el script comprueba en nuestra
   trayectoria que la retencion no se cierra mientras la bomba gira.
   Eventos por tramos continuos por la derecha (tramo = 1 + numero de time >= tEv[k])."
  constant Real Tref = 273.15 "Referencia de la energia sensible [K]";
  parameter Real rho = 1000 "Densidad [kg/m3]";
  parameter Real cp = 4180 "Cp [J/(kg K)]";
  parameter Real g = 9.81 "Gravedad [m/s2]";
  parameter Real p_sump = 101325 "Presion de la frontera Sump [Pa]";
  parameter Real z_sump = 0 "Cota de Sump [m]";
  parameter Real p_drain = 101325 "Presion de la frontera Drain [Pa]";
  parameter Real z_drain = 0 "Cota de Drain [m]";
  parameter Real T_drain = 293.15 "Temperatura de Drain [K]";
  parameter Real zt_drain = 0 "Trazador de Drain [-]";
  parameter Real zJ[4] = {0, 3, 0, 0} "Cota de J1..J4 [m]";
  parameter Real A = 1 "Seccion de TK [m2]";
  parameter Real zb = 4 "Cota del fondo de TK [m]";
  parameter Real h0 = 1 "Nivel inicial de TK [m]";
  parameter Real T0 = 293.15 "Temperatura inicial de TK [K]";
  parameter Real z0 = 0 "Trazador inicial de TK [-]";
  parameter Real pg0 = 1.2e5 "Presion inicial del gas [Pa]";
  parameter Real Vt = 3 "Volumen total del recipiente [m3]";
  parameter Real ng = 1 "Exponente politropico [-]";
  parameter Real H0 = 40 "P1: carga a caudal nulo [m]";
  parameter Real kp = 1e4 "P1: coeficiente de la curva [s2/m5]";
  parameter Real Kv[3] = {60, 40, 40} "Kv de V1, V2, V3 [m3/h]";
  parameter Real k_fill = 8e3 "fill: coeficiente cuadratico [s2/m5]";
  parameter Real r_fill = 0 "fill: coeficiente lineal [s/m2]";
  parameter Real k_drain = 2e4 "drain: coeficiente cuadratico [s2/m5]";
  parameter Real r_drain = 100 "drain: coeficiente lineal [s/m2]";
  parameter Real q_guess = 0.02 "Arranque del Newton de omc [m3/s]";
  parameter Integer nEv = 0;
  parameter Real tEv[max(nEv, 1)] = {1e30};
  parameter Real s_seq[nEv + 1] = {1} "Velocidad de P1 [-]";
  parameter Real a1_seq[nEv + 1] = {1} "Apertura de V1 [-]";
  parameter Real a2_seq[nEv + 1] = {0.5} "Apertura de V2 [-]";
  parameter Real a3_seq[nEv + 1] = {0.5} "Apertura de V3 [-]";
  parameter Real Tsump_seq[nEv + 1] = {293.15} "Temperatura de Sump [K]";
  parameter Real zsump_seq[nEv + 1] = {0} "Trazador de Sump [-]";
  final parameter Real Kvalve[3] = {(1e5/(1000*g))*(3600/Kv[i])^2 for i in 1:3};
  final parameter Real M0 = rho*A*h0;
  final parameter Real Vg0 = Vt - A*h0;
  Real M(start = M0, fixed = true) "Masa de TK [kg]";
  Real U(start = M0*cp*(T0 - Tref), fixed = true) "Energia sensible de TK [J]";
  Real Z(start = M0*z0, fixed = true) "Trazador de TK [kg]";
  Real h "Nivel de TK [m]";
  Real T "Temperatura de TK [K]";
  Real z "Trazador de TK [-]";
  Real pgas "Presion del gas [Pa]";
  Real HT "Carga de TK [m]";
  Real HJ[4](each start = 20) "Cargas de J1..J4 [m] (algebraicas)";
  Real qP1(start = q_guess), qV1(start = q_guess), qfill(start = q_guess) "Rama de llenado [m3/s]";
  Real qdrain(start = q_guess), qV2(start = q_guess), qV3(start = q_guess) "Rama de drenaje [m3/s]";
  Integer tramo "Indice del tramo activo";
  Real s, a1, a2, a3;
  Boolean bombaGira, abierta1, abierta2, abierta3 "Estado de cada elemento en el tramo activo";
  Real Eext(start = 0, fixed = true) "Energia neta que cruzo la frontera [J]";
  Real residuoEnergia "U - U0 - Eext [J]";
protected
  Real HS "Carga de Sump [m]";
  Real HD "Carga de Drain [m]";
  Real eS, zS, eT, eD;
  Real Fin[3] "Flujo que entra a TK por fill";
  Real Fout[3] "Flujo que sale de TK por drain";
equation
  tramo = 1 + sum(if time >= tEv[k] then 1 else 0 for k in 1:nEv);
  s = s_seq[tramo];
  a1 = a1_seq[tramo];
  a2 = a2_seq[tramo];
  a3 = a3_seq[tramo];
  // Condiciones como variables discretas del tramo: escritas en linea dentro del sistema
  // algebraico, omc no reevaluaba s > 0 en el evento de t = 400 s.
  bombaGira = s_seq[tramo] > 0;
  abierta1 = a1_seq[tramo] > 0;
  abierta2 = a2_seq[tramo] > 0;
  abierta3 = a3_seq[tramo] > 0;
  eS = cp*(Tsump_seq[tramo] - Tref);
  zS = zsump_seq[tramo];
  eD = cp*(T_drain - Tref);
  h = M/(rho*A);
  T = Tref + U/(M*cp);
  z = Z/M;
  eT = cp*(T - Tref);
  pgas = pg0*(Vg0/(Vt - A*h))^ng;
  HT = zb + h + pgas/(rho*g);
  HS = z_sump + p_sump/(rho*g);
  HD = z_drain + p_drain/(rho*g);
  // Leyes de los elementos
  if bombaGira then
    HJ[1] - HS = H0*s^2 - kp*qP1*noEvent(abs(qP1));
  else
    qP1 = 0;
  end if;
  if abierta1 then
    a1^2*(HJ[1] - HJ[2]) = Kvalve[1]*qV1*noEvent(abs(qV1));
  else
    qV1 = 0;
  end if;
  HJ[2] - HT = k_fill*qfill*noEvent(abs(qfill)) + r_fill*qfill;
  HT - HJ[3] = k_drain*qdrain*noEvent(abs(qdrain)) + r_drain*qdrain;
  if abierta2 then
    a2^2*(HJ[3] - HJ[4]) = Kvalve[2]*qV2*noEvent(abs(qV2));
  else
    qV2 = 0;
  end if;
  if abierta3 then
    a3^2*(HJ[4] - HD) = Kvalve[3]*qV3*noEvent(abs(qV3));
  else
    HJ[4] = HJ[3] "J4 aislada: carga indeterminada, valor arbitrario no comparado";
  end if;
  // Balances de las uniones
  qP1 = qV1;
  qV1 = qfill;
  qdrain = qV2;
  qV2 = qV3;
  // Transporte por donante (la union lleva las propiedades de su entrada)
  Fin = rho*qfill*noEvent(if qfill >= 0 then {1, eS, zS} else {1, eT, z});
  Fout = rho*qdrain*noEvent(if qdrain >= 0 then {1, eT, z} else {1, eD, zt_drain});
  der(M) = Fin[1] - Fout[1];
  der(U) = Fin[2] - Fout[2];
  der(Z) = Fin[3] - Fout[3];
  // Libro externo con los puertos de frontera (P1 en Sump, V3 en Drain), no con los de TK
  der(Eext) = rho*qP1*noEvent(if qP1 >= 0 then eS else eT) - rho*qV3*noEvent(if qV3 >= 0 then eT else eD);
  residuoEnergia = U - M0*cp*(T0 - Tref) - Eext;
end PresionPlantaEventos;
