%% ANOVA Campana RIPE Atlas - JITTER Starlink LEO (Caso de estudio PERS)
% Pipeline rubrica Tema 4 (pasos 1-4). Respuesta: jitter (ms), variacion del
% RTT entre pings consecutivos dentro de cada run.
% Factores de diseno: Hora (0/6/12/18), Dia (laboral/finde),
% Destino (intra/extra-ASN). Bloque: Probe (sonda, 8 niveles, geografia).
% Mismo modelo que RTT: 4 efectos principales + interacciones 2-via SOLO
% entre Hora/Dia/Destino (probe es bloque; se evita la singularidad
% probe x destino, confundidos porque intra-ASN solo existe en 5 de 8 sondas).
clear; clc; close all;

base = fileparts(mfilename('fullpath'));
csv  = fullfile(base,'RIPE_ANOVA.csv');
figd = fullfile(base,'FIGS','RIPE_JITTER');
if ~exist(figd,'dir'); mkdir(figd); end

T = readtable(csv);
y     = T.jitter;
hour  = categorical(T.hour);
day   = categorical(T.day);
dest  = categorical(T.dest);
probe = categorical(T.probe);
% descartar filas sin jitter valido
ok = ~isnan(y) & y>0;
y=y(ok); hour=hour(ok); day=day(ok); dest=dest(ok); probe=probe(ok);
G  = {hour, day, dest, probe};
vn = {'Hora','Dia','Destino','Probe'};
fprintf('N = %d observaciones (jitter)\n', numel(y));

model = [eye(4); 1 1 0 0; 1 0 1 0; 0 1 1 0];

%% PASO 1 - Boxplots exploratorios por factor (escala log)
f1 = figure('Position',[100 100 720 600],'Visible','off');
for i=1:4
    subplot(2,2,i);
    boxplot(y, G{i});
    set(gca,'YScale','log'); ylabel('Jitter (ms)'); title(vn{i}); grid on;
end
exportgraphics(f1, fullfile(figd,'01_boxplots.pdf'),'ContentType','vector');

%% PASO 2 - ANOVA + diagnostico de residuos (crudo / log10 / rango)
ylog  = log10(y);
yrank = tiedrank(y);
cands = {y,'crudo'; ylog,'log10'; yrank,'rango'};
fprintf('\n=== Diagnostico de residuos por transformacion ===\n');
fprintf('%-8s %10s %10s\n','Escala','Skewness','Kurtosis');
diag = zeros(3,2);
for k=1:3
    [~,~,st] = anovan(cands{k,1}, G, 'model',model, ...
        'varnames', vn, 'display','off');
    r = st.resid;
    diag(k,:) = [skewness(r), kurtosis(r)];
    fprintf('%-8s %10.4f %10.4f\n', cands{k,2}, diag(k,1), diag(k,2));
end
score = abs(diag(:,1)) + abs(diag(:,2)-3);
[~,best] = min(score);
ybest = cands{best,1}; lbl = cands{best,2};
fprintf('--> Transformacion seleccionada: %s\n', lbl);

[~,~,stB] = anovan(ybest, G, 'model',model,'varnames',vn,'display','off');
f2 = figure('Position',[100 100 500 450],'Visible','off');
qqplot(stB.resid); title(sprintf('QQ-plot residuos jitter (%s)', lbl)); grid on;
exportgraphics(f2, fullfile(figd,'02_qqplot.pdf'),'ContentType','vector');

%% PASO 3 - ANOVA depurado: tabla ordenada por %% varianza (SS / MSS)
[p,tbl,stats,terms] = anovan(ybest, G, 'model',model, ...
    'varnames', vn, 'sstype', 3, 'display','off');
hdr = tbl(1,:);
cSS = find(strcmp(hdr,'Sum Sq.'));
cF  = find(strcmp(hdr,'F'));
cP  = find(strcmp(hdr,'Prob>F'));
SStot = tbl{strcmp(tbl(:,1),'Total'), cSS};
fprintf('\n=== ANOVA jitter (%s) - terminos ordenados por %% varianza ===\n', lbl);
fprintf('%-14s %12s %8s %12s %10s\n','Termino','SumSq','%%Var','F','p-value');
rows = 2:size(tbl,1)-2;
src=tbl(rows,1); SS=cell2mat(tbl(rows,cSS));
Fv=tbl(rows,cF); Pv=tbl(rows,cP);
pct = SS./SStot*100;
[~,ord]=sort(pct,'descend');
for j=ord'
    fv=Fv{j}; pv=Pv{j};
    if isempty(fv); fv=NaN; end; if isempty(pv); pv=NaN; end
    fprintf('%-14s %12.4g %7.2f%% %12.4g %10.3g\n', src{j}, SS(j), pct(j), fv, pv);
end
fprintf('SS Total = %.4g | SS Error = %.4g (%.2f%%)\n', SStot, ...
    tbl{strcmp(tbl(:,1),'Error'),cSS}, tbl{strcmp(tbl(:,1),'Error'),cSS}/SStot*100);

%% PASO 4 - Posthoc multcompare SOLO sobre factores significativos (por %%var)
Pv_num = nan(numel(Pv),1);
for ii=1:numel(Pv)
    v=Pv{ii}; if ~isempty(v)&&isnumeric(v); Pv_num(ii)=v(1); end
end
sig = find(pct>0 & (Pv_num<0.05));
[~,sord]=sort(pct(sig),'descend'); sig=sig(sord);
done=0;
for j=sig'
    nm=src{j};
    parts=strsplit(nm,':'); dims=zeros(1,numel(parts)); ok2=true;
    for q=1:numel(parts)
        idx=find(strcmp(vn,strtrim(parts{q})));
        if isempty(idx); ok2=false; break; end
        dims(q)=idx;
    end
    if ~ok2; continue; end
    multcompare(stats,'Dimension',dims,'Display','on');
    if numel(dims)>1; set(gcf,'Position',[100 100 780 540]);
    else;            set(gcf,'Position',[100 100 660 460]); end
    title(sprintf('Posthoc jitter %s (%.2f%% var)', nm, pct(j)));
    safe=strrep(nm,':','_x_');
    exportgraphics(gcf, fullfile(figd, sprintf('03_posthoc_%s.pdf', safe)),'ContentType','vector');
    done=done+1;
end
fprintf('\nPosthoc generado para %d factores significativos.\n',done);

%% Cross-check MEDA parglm
try
    F = [double(hour) double(day) double(dest) double(probe)];
    [Tp,~] = parglm(ybest, F, 'model',{[1 2],[1 3],[2 3]});
    fprintf('\n=== MEDA parglm (cross-check, permutacion) ===\n');
    disp(Tp);
catch ME
    fprintf('parglm aviso: %s\n', ME.message);
end

% medianas intra/extra y por probe para el texto
fprintf('\nJitter mediano: intra=%.2f extra=%.2f ms\n', ...
    median(y(dest=='intra')), median(y(dest=='extra')));
fprintf('FIGURAS guardadas en %s\nLISTO jitter RIPE.\n', figd);
