% Comprobación a mano de la herramienta de imputación, con funciones propias de MATLAB.
%
% Uso: abre este archivo (comprobar.m) en MATLAB, elige el caso y ejecútalo (Run). Los CSV se buscan en la carpeta
% del script; si lo copias a otro sitio (p. ej. un .mlx nuevo), pon en `carpeta` la ruta de benchmark/comprobacion.
% Antes, genera los CSV con:  python benchmark/exportar_comprobacion.py
%
% 1. Lee <caso>_entrada.csv (los datos con huecos) e imputa con MATLAB, SIN mirar lo del programa.
% 2. Lee <caso>_programa.csv (lo que imputó la herramienta) y lo compara punto a punto.
% 3. Guarda la tabla <caso>_comparacion.csv y dibuja, para cada método, tu imputación y la del programa.
%
% Para guardarlo todo en un PDF (tabla y gráficos), en la Command Window:
%   caso = "bloque_6";
%   f = publish("comprobar.m", struct("format", "pdf", "showCode", false));
%   movefile(f, caso + ".pdf")
% ("showCode", true si quieres que salga también el código.)

if ~exist("caso", "var")
    caso = "bloque_6";        % "meses_sueltos", "bloque_6" o "crisis_2008"
end
if ~exist("carpeta", "var")
    carpeta = fileparts(mfilename("fullpath"));             % la carpeta de este script
    if ~isfile(fullfile(carpeta, caso + "_entrada.csv"))
        carpeta = pwd;                                       % si no están ahí, la carpeta actual de MATLAB
    end
end
if ~isfile(fullfile(carpeta, caso + "_entrada.csv"))
    error("No encuentro %s_entrada.csv en %s. Pon en la variable carpeta la ruta de benchmark/comprobacion " + ...
          "o genera los CSV con: python benchmark/exportar_comprobacion.py", caso, carpeta);
end

entrada = readtable(fullfile(carpeta, caso + "_entrada.csv"), "TextType", "string");
fecha = datetime(entrada.fecha, "InputFormat", "yyyy-MM");
original = entrada.original;
y = entrada.con_huecos;                       % NaN donde se ha quitado el dato
hueco = isnan(y);
t = (1:numel(y))';
X = [entrada.produccion_industrial, entrada.paro, entrada.precios_ipca, entrada.confianza_consumidor];

%% 1. Tus imputaciones (una columna por método, con el mismo nombre que en el programa)
mia = struct();
mia.interpolacion   = fillmissing(y, "linear", "EndValues", "nearest");
mia.pchip           = fillmissing(y, "pchip",  "EndValues", "nearest");
mia.makima          = fillmissing(y, "makima", "EndValues", "nearest");
mia.ultimo_valor    = fillmissing(y, "previous");
mia.siguiente_valor = fillmissing(y, "next");
mia.media           = fillmissing(y, "constant", mean(y, "omitnan"));
mia.mediana         = fillmissing(y, "constant", median(y, "omitnan"));

% spline cúbica NATURAL (la de la herramienta). OJO: fillmissing(y,"spline") es "not-a-knot" y sale distinta.
mia.polinomica = y;
if exist("csape", "file")                                   % con la Curve Fitting Toolbox
    mia.polinomica(hueco) = fnval(csape(t(~hueco), y(~hueco), "variational"), t(hueco));
else                                                        % sin ella, la spline natural de los libros (abajo)
    mia.polinomica(hueco) = spline_natural(t(~hueco), y(~hueco), t(hueco));
end

% regresión lineal (mínimos cuadrados) sobre las cuatro explicativas, con los meses conocidos
A = [ones(numel(y), 1), X];
coeficientes = A(~hueco, :) \ y(~hueco);
mia.regresion = y;
mia.regresion(hueco) = A(hueco, :) * coeficientes;

% EM: con las explicativas completas (como en estos casos), el EM converge a la misma predicción que la regresión
mia.em = mia.regresion;

% medias móviles (k = 3, el valor por defecto del programa): para cada hueco, los k datos CONOCIDOS más cercanos antes
% (y, en las centradas, también los k más cercanos después). Ponderadas: cada dato pesa 1 / su distancia en meses.
% OJO: movmean de MATLAB usa una ventana de meses, no de datos conocidos, y sale distinta.
k = 3;
conocidos = find(~hueco);
mia.media_movil = y; mia.media_movil_atras = y; mia.media_movil_pond = y; mia.media_movil_pond_atras = y;
for i = find(hueco)'
    antes = conocidos(conocidos < i); antes = antes(max(1, end - k + 1):end);
    despues = conocidos(conocidos > i); despues = despues(1:min(k, end));
    centrados = [antes; despues];
    mia.media_movil(i)            = mean(y(centrados));
    mia.media_movil_atras(i)      = mean(y(antes));
    mia.media_movil_pond(i)       = sum(y(centrados) ./ abs(centrados - i)) / sum(1 ./ abs(centrados - i));
    mia.media_movil_pond_atras(i) = sum(y(antes) ./ abs(antes - i)) / sum(1 ./ abs(antes - i));
end

% media estacional (periodo 12): se quita una recta ajustada a lo conocido, se rellena cada hueco con la media de los
% meses conocidos del mismo mes del año y se vuelve a sumar la recta
periodo = 12;
recta = polyfit(t(~hueco), y(~hueco), 1);
tendencia = polyval(recta, t);
resto = y - tendencia;
mes = mod(t - 1, periodo);
mia.media_estacional = y;
for i = find(hueco)'
    mismo_mes = (mes == mes(i)) & ~hueco;
    mia.media_estacional(i) = tendencia(i) + mean(resto(mismo_mes));
end

% Sin comprobar aquí: la regresión estocástica y la imputación múltiple son aleatorias (otro generador de números
% aleatorios no da los mismos valores); se comprueban por su distribución en R, con comprobar_aleatorios.R.

%% 2. Comparación con el programa
programa = readtable(fullfile(carpeta, caso + "_programa.csv"), "TextType", "string");
metodos = string(fieldnames(mia));
comparacion = table();
fprintf("\n%-18s %14s %14s %14s\n", "método", "máx |mía-prog|", "RMSE mía", "RMSE programa");
for k = 1:numel(metodos)
    m = metodos(k);
    tuya = mia.(m)(hueco);
    suya = programa.(m)(hueco);
    real = original(hueco);
    filas = table(repmat(m, sum(hueco), 1), entrada.fecha(hueco), real, tuya, suya, tuya - suya, ...
        'VariableNames', ["metodo", "fecha", "original", "mia", "programa", "diferencia"]);
    comparacion = [comparacion; filas]; %#ok<AGROW>
    fprintf("%-18s %14.6f %14.4f %14.4f\n", m, max(abs(tuya - suya)), ...
        sqrt(mean((tuya - real).^2)), sqrt(mean((suya - real).^2)));
end
writetable(comparacion, fullfile(carpeta, caso + "_comparacion.csv"));
disp(comparacion(1:min(12, height(comparacion)), :))

%% 3. Gráficos: a la izquierda tu imputación, a la derecha la del programa
zona = find(hueco, 1) - 24 : find(hueco, 1, "last") + 24;     % dos años antes y después de los huecos
zona = zona(zona >= 1 & zona <= numel(y));
for k = 1:numel(metodos)
    m = metodos(k);
    figure("Name", m, "NumberTitle", "off", "Position", [100 100 1100 380]);
    tiledlayout(1, 2, "TileSpacing", "compact");
    titulos = ["Mía (MATLAB)", "Programa"];
    datos = {mia.(m), programa.(m)};
    for lado = 1:2
        nexttile; hold on; grid on
        plot(fecha(zona), original(zona), "-", "Color", [0.6 0.6 0.6], "DisplayName", "original");
        plot(fecha(zona), y(zona), "k.", "MarkerSize", 10, "DisplayName", "conocido");
        imputado = datos{lado};
        enHueco = hueco; enHueco(setdiff(1:numel(y), zona)) = false;
        plot(fecha(enHueco), imputado(enHueco), "o", "Color", [0.85 0.33 0.10], "LineWidth", 1.5, "DisplayName", "imputado");
        title(titulos(lado) + " — " + m, "Interpreter", "none");
        legend("Location", "best");
    end
end

% ---- Función auxiliar ----
function v = spline_natural(x, y, xi)
% Spline cúbica natural (segunda derivada 0 en los extremos) que pasa por (x, y), evaluada en xi (dentro de [x(1), x(end)]).
% Burden y Faires, "Análisis numérico", algoritmo 3.4: se resuelve el sistema tridiagonal de las segundas derivadas.
    n = numel(x); h = diff(x);
    A = zeros(n); b = zeros(n, 1);
    A(1, 1) = 1; A(n, n) = 1;
    for i = 2:n-1
        A(i, i-1:i+1) = [h(i-1), 2 * (h(i-1) + h(i)), h(i)];
        b(i) = 6 * ((y(i+1) - y(i)) / h(i) - (y(i) - y(i-1)) / h(i-1));
    end
    M = A \ b;                                              % segundas derivadas en cada dato
    v = zeros(size(xi));
    for k = 1:numel(xi)
        j = find(x <= xi(k), 1, "last"); j = min(j, n - 1);
        a = (x(j+1) - xi(k)) / h(j); c = (xi(k) - x(j)) / h(j);
        v(k) = a * y(j) + c * y(j+1) + ((a^3 - a) * M(j) + (c^3 - c) * M(j+1)) * h(j)^2 / 6;
    end
end
