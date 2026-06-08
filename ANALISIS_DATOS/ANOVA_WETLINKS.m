%% ANOVA WetLinks - Throughput Starlink LEO (Caso de estudio PERS)
% Pipeline rubrica Tema 4 (pasos 1-4): boxplots -> ANOVA + diagnostico
% residuos -> transformacion solo si hace falta -> seleccion por MSS
% (%varianza) -> posthoc multcompare. Motor: anovan (Stats) + parglm (MEDA).
% Respuesta: throughput de descarga (Mbps). Factores: hora, dia, meteo, sede.
clear; clc; close all;

base = fileparts(mfilename('fullpath'));
csv  = fullfile(base,'WETLINKS_ANOVA.csv');
figd = fullfile(base,'FIGS','WETLINKS');
if ~exist(figd,'dir'); mkdir(figd); end

T = readtable(csv);
y  = T.thr_mbps;
hour  = categorical(T.hour);
day   = categorical(T.day);
meteo = categorical(T.meteo);
site  = categorical(T.site);
G  = {hour, day, meteo, site};
vn = {'Hora','Dia','Meteo','Sede'};
fprintf('N = %d observaciones\n', numel(y));

%% PASO 1 - Boxplots exploratorios por factor (escala log)
f1 = figure('Position',[100 100 720 600],'Visible','off');
for i=1:4
    subplot(2,2,i);
    boxplot(y, G{i});
    set(gca,'YScale','log','FontSize',12); title(vn{i}); grid on;
    if mod(i,2)==1; ylabel('Throughput (Mbps)'); end
end
exportgraphics(f1, fullfile(figd,'01_boxplots.pdf'),'ContentType','vector');

%% PASO 2 - ANOVA + diagnostico de residuos sobre 3 escalas
% Probamos crudo, log10 y rango; elegimos la que cumpla asunciones
% (skewness en [-0.5,0.5], kurtosis en [2,6]).
ylog  = log10(y);
yrank = tiedrank(y);
cands = {y,'crudo'; ylog,'log10'; yrank,'rango'};
fprintf('\n=== Diagnostico de residuos por transformacion ===\n');
fprintf('%-8s %10s %10s\n','Escala','Skewness','Kurtosis');
diag = zeros(3,2);
for k=1:3
    [~,~,st] = anovan(cands{k,1}, G, 'model','interaction', ...
        'varnames', vn, 'display','off');
    r = st.resid;
    diag(k,:) = [skewness(r), kurtosis(r)];
    fprintf('%-8s %10.4f %10.4f\n', cands{k,2}, diag(k,1), diag(k,2));
end
% criterio: distancia a (skew=0, kurt=3)
score = abs(diag(:,1)) + abs(diag(:,2)-3);
[~,best] = min(score);
ybest = cands{best,1}; lbl = cands{best,2};
fprintf('--> Transformacion seleccionada: %s\n', lbl);

% QQ-plot de los residuos del modelo elegido
[~,~,stB] = anovan(ybest, G, 'model','interaction','varnames',vn,'display','off');
f2 = figure('Position',[100 100 540 470],'Visible','off');
qqplot(stB.resid); title(sprintf('QQ-plot residuos (%s)', lbl)); grid on;
set(gca,'FontSize',12);
exportgraphics(f2, fullfile(figd,'02_qqplot.pdf'),'ContentType','vector');

%% PASO 3 - ANOVA depurado: tabla + seleccion por MSS (%% varianza)
[p,tbl,stats,terms] = anovan(ybest, G, 'model','interaction', ...
    'varnames', vn, 'sstype', 3, 'display','off');
% indices de columnas por nombre de cabecera
hdr = tbl(1,:);
cSS = find(strcmp(hdr,'Sum Sq.'));
cMS = find(strcmp(hdr,'Mean Sq.'));
cF  = find(strcmp(hdr,'F'));
cP  = find(strcmp(hdr,'Prob>F'));
SStot = tbl{strcmp(tbl(:,1),'Total'), cSS};
fprintf('\n=== ANOVA (%s) - terminos ordenados por %% varianza (SS) ===\n', lbl);
fprintf('%-22s %12s %8s %12s %10s\n','Termino','SumSq','%%Var','F','p-value');
rows = 2:size(tbl,1)-2;   % excluye cabecera, Error y Total
src=tbl(rows,1); SS=cell2mat(tbl(rows,cSS)); MS=cell2mat(tbl(rows,cMS));
Fv=tbl(rows,cF); Pv=tbl(rows,cP);
pct = SS./SStot*100;
[~,ord]=sort(pct,'descend');
for j=ord'
    fv=Fv{j}; pv=Pv{j};
    if isempty(fv); fv=NaN; end; if isempty(pv); pv=NaN; end
    fprintf('%-22s %12.3g %7.2f%% %12.3g %10.3g\n', src{j}, SS(j), pct(j), fv, pv);
end
fprintf('SS Total = %.4g | SS Error = %.4g (%.2f%%)\n', SStot, ...
    tbl{strcmp(tbl(:,1),'Error'),cSS}, tbl{strcmp(tbl(:,1),'Error'),cSS}/SStot*100);

%% PASO 4 - Posthoc multcompare SOLO sobre terminos significativos relevantes
% Ordenados por relevancia (MSS/%var). Comparamos los factores principales
% con mayor varianza explicada y p<0.05.
Pv_num = nan(numel(Pv),1);
for ii=1:numel(Pv)
    v=Pv{ii};
    if ~isempty(v) && isnumeric(v); Pv_num(ii)=v(1); end
end
sig = find(pct>0 & (Pv_num<0.05));
[~,sord]=sort(pct(sig),'descend'); sig=sig(sord);
done=0;
for j=sig'
    nm=src{j};
    parts=strsplit(nm,':'); dims=zeros(1,numel(parts)); ok=true;
    for q=1:numel(parts)
        idx=find(strcmp(vn,strtrim(parts{q})));
        if isempty(idx); ok=false; break; end
        dims(q)=idx;
    end
    if ~ok; continue; end                     % principal e interaccion
    multcompare(stats,'Dimension',dims,'Display','on');
    ax=gca; yl=get(ax,'YTickLabel');
    yl=regexprep(yl,'(Hora|Dia|Sede|Meteo|Destino|Probe)=','');
    set(ax,'YTickLabel',yl,'FontSize',12);
    if numel(dims)>1; set(gcf,'Position',[100 100 560 520]);
    else;            set(gcf,'Position',[100 100 540 420]); end
    title(sprintf('Posthoc %s (%.2f%% var)', nm, pct(j)));
    safe=strrep(nm,':','_x_');
    exportgraphics(gcf, fullfile(figd, sprintf('03_posthoc_%s.pdf', safe)),'ContentType','vector');
    done=done+1;
end
fprintf('\nPosthoc generado para %d factores principales significativos.\n',done);

%% Cross-check con MEDA Toolbox (parglm) - confirma SS/p por permutacion
try
    F = [double(hour) double(day) double(meteo) double(site)];
    [Tp, parglmo] = parglm(ybest, F, 'model','interaction'); %#ok<ASGLU>
    fprintf('\n=== MEDA parglm (cross-check, permutacion) ===\n');
    disp(Tp);
catch ME
    fprintf('parglm aviso: %s\n', ME.message);
end

fprintf('\nFIGURAS guardadas en %s\n', figd);
fprintf('LISTO WetLinks.\n');
