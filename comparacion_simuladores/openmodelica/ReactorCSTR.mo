within ;
model ReactorCSTR
  "Caso dynamic-reactor/v1: tanque agitado con A -> B, Arrhenius y camisa de T prescrita.
   Ecuaciones escritas a mano, equivalentes a dynamic_reactor._terms y _derivatives:
     dC_A/dt = (q/V)(C_A,in - C_A) - r,  dC_B/dt = (q/V)(C_B,in - C_B) + r,
     r = k0 exp(-E/(R T)) max(C_A, 0)^n,
     rho Cp V dT/dt = rho Cp q (T_in - T) + (-dH) r V + UA (T_c - T) + Q_ext.
   Entradas constantes por tramos, continuas por la derecha (tramo = 1 + numero de
   eventos con time >= tEv[k]). Libro de energia integrado como en el modulo."
  constant Real Tref = 298.15 "Referencia de la entalpia sensible (TREF del modulo) [K]";
  parameter Real V = 0.1 "Volumen [m3]";
  parameter Real rho = 1000 "Densidad [kg/m3]";
  parameter Real cp = 4000 "Cp [J/(kg K)]";
  parameter Real UA = 2000 "Camisa [W/K]";
  parameter Real n = 1 "Orden de reaccion en A [-]";
  parameter Real k0 = 1e6 "Factor preexponencial [unidades SI]";
  parameter Real ER = 6000 "E/R [K]";
  parameter Real dH = -5e4 "Calor de reaccion [J/mol]";
  parameter Real CA0 = 0 "C_A inicial [mol/m3]";
  parameter Real CB0 = 0 "C_B inicial [mol/m3]";
  parameter Real T0 = 300 "T inicial [K]";
  // Entradas por tramos
  parameter Integer nEv = 0;
  parameter Real tEv[max(nEv, 1)] = {1e30};
  parameter Real q_seq[nEv + 1] = {1e-4} "Caudal [m3/s]";
  parameter Real CAin_seq[nEv + 1] = {1000} "C_A de la alimentacion [mol/m3]";
  parameter Real CBin_seq[nEv + 1] = {0} "C_B de la alimentacion [mol/m3]";
  parameter Real Tin_seq[nEv + 1] = {300} "T de la alimentacion [K]";
  parameter Real Tc_seq[nEv + 1] = {300} "T de la camisa [K]";
  parameter Real Qext_seq[nEv + 1] = {0} "Calor externo [W]";
  final parameter Real E0 = rho*cp*V*(T0 - Tref) "Energia sensible inicial [J]";
  Real CA(start = CA0, fixed = true) "Concentracion de A [mol/m3]";
  Real CB(start = CB0, fixed = true) "Concentracion de B [mol/m3]";
  Real T(start = T0, fixed = true) "Temperatura [K]";
  Integer tramo "Indice del tramo de entradas activo";
  Real q, CAin, CBin, Tin, Tc, Qext;
  Real k "Constante cinetica [SI]";
  Real r "Velocidad de reaccion [mol/(m3 s)]";
  Real Hin "rho Cp q (T_in - Tref) [W]";
  Real Hout "rho Cp q (T - Tref) [W]";
  Real Qr "(-dH) r V [W]";
  Real Qj "UA (T_c - T) [W]";
  Real Eext(start = 0, fixed = true) "Energia neta que cruzo la frontera [J]";
  Real residuoEnergia "rho Cp V (T - Tref) - E0 - Eext [J]";
equation
  tramo = 1 + sum(if time >= tEv[i] then 1 else 0 for i in 1:nEv);
  q = q_seq[tramo];
  CAin = CAin_seq[tramo];
  CBin = CBin_seq[tramo];
  Tin = Tin_seq[tramo];
  Tc = Tc_seq[tramo];
  Qext = Qext_seq[tramo];
  k = k0*exp(-ER/T);
  r = k*noEvent(max(CA, 0))^n;
  Hin = rho*cp*q*(Tin - Tref);
  Hout = rho*cp*q*(T - Tref);
  Qr = -dH*r*V;
  Qj = UA*(Tc - T);
  der(CA) = (q*CAin - q*CA - r*V)/V;
  der(CB) = (q*CBin - q*CB + r*V)/V;
  der(T) = (Hin - Hout + Qr + Qj + Qext)/(rho*cp*V);
  der(Eext) = Hin - Hout + Qr + Qj + Qext;
  residuoEnergia = rho*cp*V*(T - Tref) - E0 - Eext;
end ReactorCSTR;
