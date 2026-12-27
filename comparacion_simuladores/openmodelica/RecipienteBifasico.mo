within ;
model RecipienteBifasico
  "Caso dynamic-phase-vessel/v1 en regimen bifasico (sin cambio de regimen).
   Recipiente rigido de agua con equilibrio liquido-vapor y metal a la temperatura del agua.
   Ecuaciones escritas a mano, equivalentes a dynamic_phase_vessel (_two_phase_state, _rates,
   initial_inventory); propiedades IAPWS-IF97 de la Modelica Standard Library
   (Modelica.Media.Water.IF97_Utilities), una implementacion distinta de steam_tables.py:
     estados: masa total M y energia interna total U (agua + metal);
     T resuelve M [u_f + x (u_g - u_f)] + m_t c_t (T - Tref) = U,  x = (V/M - v_f)/(v_g - v_f),
     con p = p_sat(T) y liquido (region 1) y vapor (region 2) evaluados en (p_sat(T), T);
     dM/dt = m_alim - m_vapor - m_purga
     dU/dt = Q + m_alim h_alim(p_alim, T_alim) - m_vapor h_g - m_purga h_f.
   Inicio: T0 = T_sat(p0), liquido V_l0/v_f y vapor (V - V_l0)/v_g en (p_sat(T0), T0).
   Entradas por tramos continuas por la derecha."
  import IF = Modelica.Media.Water.IF97_Utilities;
  constant Real Tref = 273.15 "Referencia de la energia del metal [K]";
  parameter Real V = 1 "Volumen del recipiente [m3]";
  parameter Real m_metal = 0 "Masa de metal [kg]";
  parameter Real cp_metal = 0 "Cp del metal [J/(kg K)]";
  parameter Real p0 = 1e6 "Presion inicial [Pa]";
  parameter Real Vl0 = 0.5 "Volumen inicial de liquido [m3]";
  parameter Real level_area = 1 "Area para el nivel [m2]";
  parameter Integer nEv = 0;
  parameter Real tEv[max(nEv, 1)] = {1e30};
  parameter Real feed_seq[nEv + 1] = {0} "Agua de alimentacion [kg/s]";
  parameter Real Tfeed_seq[nEv + 1] = {300} "T de la alimentacion [K]";
  parameter Real pfeed_seq[nEv + 1] = {1e7} "p de la alimentacion [Pa]";
  parameter Real steam_seq[nEv + 1] = {0} "Salida de vapor saturado [kg/s]";
  parameter Real drain_seq[nEv + 1] = {0} "Purga de liquido saturado [kg/s]";
  parameter Real heat_seq[nEv + 1] = {0} "Calor [W]";
  final parameter Real T0 = IF.BaseIF97.Basic.tsat(p0) "T_sat(p0) [K]";
  final parameter Real ps0 = IF.BaseIF97.Basic.psat(T0);
  final parameter Real vf0 = 1/IF.rho_pT(ps0, T0, 1);
  final parameter Real vg0 = 1/IF.rho_pT(ps0, T0, 2);
  final parameter Real uf0 = IF.h_pT(ps0, T0, 1) - ps0*vf0;
  final parameter Real ug0 = IF.h_pT(ps0, T0, 2) - ps0*vg0;
  final parameter Real M0 = Vl0/vf0 + (V - Vl0)/vg0;
  final parameter Real U0 = Vl0/vf0*uf0 + (V - Vl0)/vg0*ug0 + m_metal*cp_metal*(T0 - Tref);
  Real M(start = M0, fixed = true) "Masa total de agua [kg]";
  Real U(start = U0, fixed = true) "Energia interna total [J]";
  Real T(start = T0) "Temperatura de saturacion [K] (algebraica)";
  Real p "Presion [Pa]";
  Real vf, vg, hf, hg, uf, ug;
  Real x "Titulo [-]";
  Real Vl "Volumen de liquido [m3]";
  Real level "Nivel = V_l / area [m]";
  Integer tramo "Indice del tramo activo";
  Real mfeed, msteam, mdrain, Q, hfeed;
  Real Eext(start = 0, fixed = true) "Energia neta que cruzo la frontera [J]";
  Real residuoEnergia "U - U0 - Eext [J]";
equation
  tramo = 1 + sum(if time >= tEv[k] then 1 else 0 for k in 1:nEv);
  mfeed = feed_seq[tramo];
  msteam = steam_seq[tramo];
  mdrain = drain_seq[tramo];
  Q = heat_seq[tramo];
  hfeed = IF.h_pT(pfeed_seq[tramo], Tfeed_seq[tramo], 1);
  p = IF.BaseIF97.Basic.psat(T);
  vf = 1/IF.rho_pT(p, T, 1);
  vg = 1/IF.rho_pT(p, T, 2);
  hf = IF.h_pT(p, T, 1);
  hg = IF.h_pT(p, T, 2);
  uf = hf - p*vf;
  ug = hg - p*vg;
  x = (V/M - vf)/(vg - vf);
  M*(uf + x*(ug - uf)) + m_metal*cp_metal*(T - Tref) = U;
  Vl = M*(1 - x)*vf;
  level = Vl/level_area;
  der(M) = mfeed - msteam - mdrain;
  der(U) = Q + mfeed*hfeed - msteam*hg - mdrain*hf;
  der(Eext) = Q + mfeed*hfeed - msteam*hg - mdrain*hf;
  residuoEnergia = U - U0 - Eext;
end RecipienteBifasico;
