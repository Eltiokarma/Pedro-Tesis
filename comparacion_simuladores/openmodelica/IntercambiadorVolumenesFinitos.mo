within ;
model IntercambiadorVolumenesFinitos
  "Intercambiador de dos corrientes con pared finita por volúmenes finitos (N celdas),
   upwind de primer orden, cocorriente o contracorriente, propiedades constantes.
   Ecuaciones escritas a mano, equivalentes a dynamic_heat_exchanger._coefficients y _rates.
   Entradas constantes por tramos: valor inicial y hasta nEv cambios en tEv[k]
   (continuas por la derecha); una entrada que no cambia en el evento k repite su valor."
  constant Real Tref = 273.15 "Referencia de energía [K]";
  parameter Integer N = 20 "Celdas axiales";
  parameter Boolean contracorriente = true annotation(Evaluate = true);
  // Geometría
  parameter Real L = 2 "Longitud [m]";
  parameter Real Ax_h = 0.005 "Sección de paso caliente [m2]";
  parameter Real Ax_c = 0.005 "Sección de paso frío [m2]";
  parameter Real A_h = 1 "Área de intercambio caliente [m2]";
  parameter Real A_c = 1 "Área de intercambio frío [m2]";
  // Fluidos
  parameter Real rho_h = 1000, cp_h = 4180, rho_c = 1000, cp_c = 4180;
  // Pared
  parameter Real e_w = 0.002 "Espesor [m]";
  parameter Real k_w = 15 "Conductividad [W/(m K)]";
  parameter Real rho_w = 7800, cp_w = 500;
  // Películas
  parameter Real h_h = 1000, h_c = 1000 "Coeficientes de película [W/(m2 K)]";
  // Condiciones iniciales
  parameter Real Th0[N] = fill(300, N), Tc0[N] = fill(300, N), Tw0[N] = fill(300, N);
  // Entradas por tramos
  parameter Integer nEv = 0;
  parameter Real tEv[max(nEv, 1)] = {1e30};
  parameter Real wh_seq[nEv + 1] = {0.2}, wc_seq[nEv + 1] = {0.2};
  parameter Real Thin_seq[nEv + 1] = {360}, Tcin_seq[nEv + 1] = {300};
  // Coeficientes derivados (mismas fórmulas que _coefficients)
  final parameter Real A_w = (A_h + A_c)/2 "Área media de pared [m2]";
  final parameter Real C_h = rho_h*Ax_h*L*cp_h/N "Capacidad por celda caliente [J/K]";
  final parameter Real C_c = rho_c*Ax_c*L*cp_c/N;
  final parameter Real C_w = rho_w*A_w*e_w*cp_w/N;
  final parameter Real G_mp = 2*k_w*A_w/e_w "Conductancia de media pared [W/K]";
  final parameter Real G_h = (if h_h*A_h > 0 then 1/(1/(h_h*A_h) + 1/G_mp) else 0)/N "Película + media pared, por celda";
  final parameter Real G_c = (if h_c*A_c > 0 then 1/(1/(h_c*A_c) + 1/G_mp) else 0)/N;
  final parameter Real E0 = C_h*sum(Th0 .- Tref) + C_c*sum(Tc0 .- Tref) + C_w*sum(Tw0 .- Tref);
  Real Th[N](start = Th0, each fixed = true);
  Real Tc[N](start = Tc0, each fixed = true);
  Real Tw[N](start = Tw0, each fixed = true);
  Real Th_up[N], Tc_up[N];
  Real F_h "Caudal de capacidad caliente [W/K]";
  Real F_c;
  Real Th_in, Tc_in, Th_out, Tc_out;
  Integer tramo "Índice del tramo de entradas activo";
  Real Eext(start = 0, fixed = true) "Entalpía neta acumulada por la frontera [J]";
  Real residuoEnergia "E_almacenada - E0 - Eext [J]";
equation
  tramo = 1 + sum(if time >= tEv[k] then 1 else 0 for k in 1:nEv);
  F_h = wh_seq[tramo]*cp_h;
  F_c = wc_seq[tramo]*cp_c;
  Th_in = Thin_seq[tramo];
  Tc_in = Tcin_seq[tramo];
  Th_up[1] = Th_in;
  for i in 2:N loop
    Th_up[i] = Th[i - 1];
  end for;
  if contracorriente then
    for i in 1:N - 1 loop
      Tc_up[i] = Tc[i + 1];
    end for;
    Tc_up[N] = Tc_in;
    Tc_out = Tc[1];
  else
    Tc_up[1] = Tc_in;
    for i in 2:N loop
      Tc_up[i] = Tc[i - 1];
    end for;
    Tc_out = Tc[N];
  end if;
  Th_out = Th[N];
  for i in 1:N loop
    C_h*der(Th[i]) = F_h*(Th_up[i] - Th[i]) - G_h*(Th[i] - Tw[i]);
    C_c*der(Tc[i]) = F_c*(Tc_up[i] - Tc[i]) - G_c*(Tc[i] - Tw[i]);
    C_w*der(Tw[i]) = G_h*(Th[i] - Tw[i]) + G_c*(Tc[i] - Tw[i]);
  end for;
  der(Eext) = F_h*(Th_in - Th_out) + F_c*(Tc_in - Tc_out);
  residuoEnergia = C_h*sum(Th .- Tref) + C_c*sum(Tc .- Tref) + C_w*sum(Tw .- Tref) - E0 - Eext;
end IntercambiadorVolumenesFinitos;
