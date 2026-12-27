within ;
model GravedadMezcla
  "Caso dynamic-gravity-network/v1 steady-level-mixing: una bomba reparte el caudal de la
   fuente Feed entre MixA y MixB; cada tanque descarga por orificio libre al exterior.
   Ecuaciones escritas a mano, equivalentes a dynamic_gravity_network._rates (estados M, U, Z;
   q = a sqrt(2 g max(h, 0))). La fuente cambia de T y trazador en tEv (continua por la derecha)."
  constant Real Tref = 273.15 "Referencia de la energia sensible [K]";
  parameter Real rho = 1000 "Densidad [kg/m3]";
  parameter Real cp = 4180 "Cp [J/(kg K)]";
  parameter Real g = 9.81 "Gravedad [m/s2]";
  parameter Real A[2] = {0.5, 0.3} "Seccion de MixA, MixB [m2]";
  parameter Real a[2] = {4e-4, 5e-4} "Area efectiva de MixA_out, MixB_out [m2]";
  parameter Real Q = 2e-3 "Caudal de FeedPump [m3/s]";
  parameter Real f[2] = {0.4, 0.6} "Reparto hacia MixA, MixB [-]";
  parameter Real h0[2] = {0.1, 0.1} "Nivel inicial [m]";
  parameter Real T0[2] = {293.15, 293.15} "Temperatura inicial [K]";
  parameter Real z0[2] = {0, 0} "Trazador inicial [-]";
  parameter Integer nEv = 0;
  parameter Real tEv[max(nEv, 1)] = {1e30};
  parameter Real Tsrc_seq[nEv + 1] = {293.15} "Temperatura de Feed [K]";
  parameter Real zsrc_seq[nEv + 1] = {0} "Trazador de Feed [-]";
  final parameter Real M0[2] = {rho*A[i]*h0[i] for i in 1:2};
  Real M[2](start = M0, each fixed = true) "Masa [kg]";
  Real U[2](start = {M0[i]*cp*(T0[i] - Tref) for i in 1:2}, each fixed = true) "Energia sensible [J]";
  Real Z[2](start = {M0[i]*z0[i] for i in 1:2}, each fixed = true) "Trazador [kg]";
  Real h[2] "Nivel [m]";
  Real T[2] "Temperatura [K]";
  Real z[2] "Fraccion de trazador [-]";
  Real qo[2] "Caudal de descarga [m3/s]";
  Integer tramo "Indice del tramo activo";
  Real Eext(start = 0, fixed = true) "Energia neta que cruzo la frontera [J]";
  Real residuoEnergia "sum(U) - sum(U0) - Eext [J]";
protected
  Real es, zs;
equation
  tramo = 1 + sum(if time >= tEv[k] then 1 else 0 for k in 1:nEv);
  es = cp*(Tsrc_seq[tramo] - Tref);
  zs = zsrc_seq[tramo];
  for i in 1:2 loop
    h[i] = M[i]/(rho*A[i]);
    T[i] = Tref + U[i]/(M[i]*cp);
    z[i] = Z[i]/M[i];
    qo[i] = a[i]*sqrt(2*g*noEvent(max(h[i], 0)));
    der(M[i]) = rho*Q*f[i] - rho*qo[i];
    der(U[i]) = rho*Q*f[i]*es - rho*qo[i]*cp*(T[i] - Tref);
    der(Z[i]) = rho*Q*f[i]*zs - rho*qo[i]*z[i];
  end for;
  der(Eext) = rho*Q*es - sum(rho*qo[i]*cp*(T[i] - Tref) for i in 1:2);
  residuoEnergia = sum(U) - sum({M0[i]*cp*(T0[i] - Tref) for i in 1:2}) - Eext;
end GravedadMezcla;
