% Comprobación por escenarios: los mismos huecos que el banco de pruebas (18 series de Eurostat x 14 escenarios), imputados
% con MATLAB y comparados con la herramienta: el RMSE de cada método en cada caso y la diferencia punto a punto.
%
% Uso: abre este archivo en MATLAB y ejecútalo (Run). Antes, genera los datos con:
%   C:\vb\Scripts\python.exe benchmark/exportar_escenarios.py
% Lee escenarios/entrada.csv y escenarios/programa.csv y escribe escenarios/matlab.csv, con una fila por caso y método:
%   caso, metodo, n (puntos quitados), rmse_matlab, rmse_programa, max_dif (máx |MATLAB − programa|),
%   sin_matlab, sin_programa (puntos que cada uno deja sin imputar).
%
% Los 15 métodos deterministas, con funciones de MATLAB o programados según su definición (los mismos que comprobar.m),
% y además lo que hace la herramienta en los casos que aquí aparecen y en comprobar.m no:
% - huecos en los extremos de la serie (las interpolaciones mantienen el valor más cercano; el último valor no imputa al
%   principio y el siguiente valor no imputa al final; las medias móviles sin vecinos no imputan);
% - explicativas con huecos: la regresión usa, en cada punto, un modelo con las explicativas que tienen dato en él;
% - el EM solo se compara cuando las explicativas están completas (entonces da lo mismo que la regresión).

if ~exist("carpeta", "var")
    carpeta = fullfile(fileparts(mfilename("fullpath")), "escenarios");
end
entrada = readtable(fullfile(carpeta, "entrada.csv"), "TextType", "string");
programa = readtable(fullfile(carpeta, "programa.csv"), "TextType", "string");
casos = readtable(fullfile(carpeta, "casos.csv"), "TextType", "string");
metodos = ["interpolacion", "pchip", "makima", "polinomica", "ultimo_valor", "siguiente_valor", "media", "mediana", ...
           "regresion", "em", "media_movil", "media_movil_atras", "media_movil_pond", "media_movil_pond_atras", "media_estacional"];

filas = cell(height(casos) * numel(metodos), 8);
k = 0;
inicio = tic;
for c = 1:height(casos)
    caso = casos.caso(c);
    e = entrada(entrada.caso == caso, :);
    p = programa(programa.caso == caso, :);
    y = e.con_huecos;
    X = e{:, startsWith(e.Properties.VariableNames, "x")};   % las explicativas (x1, x2...); NaN donde no hay
    X = X(:, any(~isnan(X), 1));
    mia = imputar_matlab(y, X, casos.periodo(c));
    quitados = p.t;                                         % los puntos quitados (los que se miden)
    real = p.original;
    for m = metodos
        suya = p.(m);
        tuya = mia.(m)(quitados);
        k = k + 1;
        diferencia = max_dif(tuya, suya);
        if m == "em" && all(isnan(tuya))                     % explicativas con huecos: aquí no se compara el EM
            diferencia = NaN;
        end
        filas(k, :) = {caso, m, numel(real), rmse(tuya, real), rmse(suya, real), diferencia, ...
                       sum(isnan(tuya)), sum(isnan(suya))};
    end
    if mod(c, 100) == 0
        fprintf("%d / %d casos (%.0f s)\n", c, height(casos), toc(inicio));
    end
end
resultado = cell2table(filas(1:k, :), "VariableNames", ...
    ["caso", "metodo", "n", "rmse_matlab", "rmse_programa", "max_dif", "sin_matlab", "sin_programa"]);
writetable(resultado, fullfile(carpeta, "matlab.csv"));

% resumen por método: la mayor diferencia en todos los casos
fprintf("\n%-24s %12s %10s\n", "método", "máx |dif|", "casos");
for m = metodos
    r = resultado(resultado.metodo == m, :);
    fprintf("%-24s %12.6f %10d\n", m, max(r.max_dif, [], "omitnan"), sum(~isnan(r.max_dif)));
end
fprintf("\nGuardado en %s\n", fullfile(carpeta, "matlab.csv"));


%% ---- Funciones auxiliares

function v = rmse(imputado, real)
% RMSE solo si todos los puntos están imputados (si no, NaN: ese método no completa el caso)
    if any(isnan(imputado))
        v = NaN;
    else
        v = sqrt(mean((imputado - real) .^ 2));
    end
end

function d = max_dif(a, b)
% máxima diferencia; un punto sin imputar en los dos cuenta como igual, y en uno solo como distinto (Inf)
    iguales_nan = isnan(a) & isnan(b);
    if any(isnan(a) ~= isnan(b))
        d = Inf;
    elseif all(iguales_nan)
        d = NaN;                                            % ninguno imputa nada: no hay nada que comparar
    else
        d = max(abs(a(~iguales_nan) - b(~iguales_nan)));
    end
end

function mia = imputar_matlab(y, X, periodo)
    hueco = isnan(y);
    t = (1:numel(y))';
    conocidos = find(~hueco);
    mia = struct();
    mia.interpolacion = fillmissing(y, "linear", "EndValues", "nearest");
    mia.pchip = fillmissing(y, "pchip", "EndValues", "nearest");
    mia.makima = fillmissing(y, "makima", "EndValues", "nearest");
    % spline natural dentro del rango de los datos; fuera, el valor más cercano (como la lineal)
    mia.polinomica = mia.interpolacion;
    dentro = hueco & t > conocidos(1) & t < conocidos(end);
    mia.polinomica(dentro) = spline_natural(t(~hueco), y(~hueco), t(dentro));
    mia.ultimo_valor = fillmissing(y, "previous");
    mia.siguiente_valor = fillmissing(y, "next");
    mia.media = fillmissing(y, "constant", mean(y, "omitnan"));
    mia.mediana = fillmissing(y, "constant", median(y, "omitnan"));

    % regresión: en cada hueco, un modelo con las explicativas que tienen dato en ese punto, ajustado con los puntos
    % donde se conocen la explicada y esas explicativas (si hay menos de columnas + 2 de esos puntos, no imputa)
    mia.regresion = y;
    disponibles = ~isnan(X);
    [patrones, ~, grupo] = unique(disponibles(hueco, :), "rows");
    posiciones = find(hueco);
    for g = 1:size(patrones, 1)
        columnas = find(patrones(g, :));
        puntos = posiciones(grupo == g);
        if isempty(columnas)
            continue
        end
        filas = ~hueco & all(~isnan(X(:, columnas)), 2);
        if sum(filas) < numel(columnas) + 2
            continue
        end
        A = [ones(sum(filas), 1), X(filas, columnas)];
        b = A \ y(filas);
        mia.regresion(puntos) = [ones(numel(puntos), 1), X(puntos, columnas)] * b;
    end
    % EM: con las explicativas completas da lo mismo que la regresión; con huecos en ellas no se compara aquí
    if all(~isnan(X), "all")
        mia.em = mia.regresion;
    else
        mia.em = nan(size(y));
    end

    % medias móviles (k = 3): los k datos conocidos más cercanos antes (y, en las centradas, también después)
    kk = 3;
    mia.media_movil = y; mia.media_movil_atras = y; mia.media_movil_pond = y; mia.media_movil_pond_atras = y;
    for i = find(hueco)'
        antes = conocidos(conocidos < i); antes = antes(max(1, end - kk + 1):end);
        despues = conocidos(conocidos > i); despues = despues(1:min(kk, end));
        centrados = [antes; despues];
        mia.media_movil(i) = mean(y(centrados));
        mia.media_movil_atras(i) = mean(y(antes));
        mia.media_movil_pond(i) = sum(y(centrados) ./ abs(centrados - i)) / sum(1 ./ abs(centrados - i));
        mia.media_movil_pond_atras(i) = sum(y(antes) ./ abs(antes - i)) / sum(1 ./ abs(antes - i));
    end
    if isempty(conocidos)
        return
    end

    % media estacional: se quita una recta ajustada a lo conocido, media de los conocidos del mismo momento del ciclo
    % (en las series anuales no hay periodo y la herramienta no la calcula)
    if periodo < 2
        mia.media_estacional = nan(size(y));
        return
    end
    recta = polyfit(t(~hueco), y(~hueco), 1);
    tendencia = polyval(recta, t);
    resto = y - tendencia;
    fase = mod(t - 1, periodo);
    mia.media_estacional = y;
    for i = find(hueco)'
        mismo = (fase == fase(i)) & ~hueco;
        mia.media_estacional(i) = tendencia(i) + mean(resto(mismo));
    end
end

function v = spline_natural(x, y, xi)
% Spline cúbica natural (segunda derivada 0 en los extremos) que pasa por (x, y), evaluada en xi (dentro de [x(1), x(end)]).
    n = numel(x); h = diff(x);
    A = sparse(n, n); b = zeros(n, 1);
    A(1, 1) = 1; A(n, n) = 1;
    for i = 2:n-1
        A(i, i-1:i+1) = [h(i-1), 2 * (h(i-1) + h(i)), h(i)];
        b(i) = 6 * ((y(i+1) - y(i)) / h(i) - (y(i) - y(i-1)) / h(i-1));
    end
    M = A \ b;
    v = zeros(size(xi));
    for k = 1:numel(xi)
        j = find(x <= xi(k), 1, "last"); j = min(j, n - 1);
        a = (x(j+1) - xi(k)) / h(j); c = (xi(k) - x(j)) / h(j);
        v(k) = a * y(j) + c * y(j+1) + ((a^3 - a) * M(j) + (c^3 - c) * M(j+1)) * h(j)^2 / 6;
    end
end
