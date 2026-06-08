%% ANOVA WetLinks - PERDIDA DE PAQUETES Starlink LEO (Caso de estudio PERS)
% Pipeline rubrica Tema 4 (pasos 1-4). Respuesta: ping_packet_loss (%) del
% ping co-localizado con cada experimento WetLinks.
% Factores: Hora (00/06/12/18), Dia (laboral/finde), Meteo (seco/lluvia),
% Sede (Enschede/Osnabruck).
% Nota: la respuesta esta fuertemente inflada en cero (~70% de ceros), por lo
% que el log usa un offset (y+0.1) para evitar -inf; el diagnostico de residuos
% decide la transformacion (se espera que gane el rango, robusto a la
% asimetria extrema y a la masa en cero).
clear; clc; close all;

base = fileparts(mfilename('fullpath'));
csv  = fullfile(base,'WETLINKS_ANOVA.csv');
figd = fullfile(base,'FIGS','WETLINKS_LOSS');
if ~exist(figd,'dir'); mkdir(figd); end

T = readtable(csv);
y  = T.ping_packet_loss;
hour  = categorical(T.hour);
day   = categorical(T.day);
meteo = categorical(T.meteo);
site  = categorical(T.site);
ok = ~isnan(y);
y=y(ok); hour=hour(ok); day=day(ok); meteo=meteo(ok); site=site(ok);
G  = {hour, day, meteo, site};
vn = {'Hora','Dia','Meteo','Sede'};
fprintf('N = %d observaciones (perdida)\n', numel(y));
fprintf('%% de ceros = %.1f%%\n', mean(y==0)*100);

%% PASO 1 - Boxplots exploratorios por factor (escala lineal; hay masa en 0)
f1 = figure('Position',[100 100 720 600],'Visible','off');
for i=1:4
    subplot(2,2,i);
    boxplot(y, G{i});
    set(gca,'FontSize',12); title(vn{i}); grid on;
    if mod(i,2)==1; ylabel('Perdida (%)'); end
end
exportgraphics(f1, fullfile(figd,'01_boxplots.pdf'),'ContentType','vector');

%% PASO 2 - ANOVA + diagnostico de residuos (crudo / log10(y+0.1) / rango)
ylog  = log10(y+0.1);
yrank = tiedrank(y);
cands = {y,'crudo'; ylog,'log10+'; yrank,'rango'};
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
score = abs(diag(:,1)) + abs(diag(:,2)-3);
[~,best] = min(score);
ybest = cands{best,1}; lbl = cands{best,2};
fprintf('--> Transformacion seleccionada: %s\n', lbl);

[~,~,stB] = anovan(ybest, G, 'model','interaction','varnames',vn,'display','off');
f2 = figure('Position',[100 100 540 470],'Visible','off');
qqplot(stB.resid); title(sprintf('QQ-plot residuos perdida (%s)', lbl)); grid on;
set(gca,'FontSize',12);
exportgraphics(f2, fullfile(figd,'02_qqplot.pdf'),'ContentType','vector');

%% PASO 3 - ANOVA depurado: tabla + seleccion por MSS (%% varianza)
[p,tbl,stats,terms] = anovan(ybest, G, 'model','interaction', ...
    'varnames', vn, 'sstype', 3, 'display','off');
hdr = tbl(1,:);
cSS = find(strcmp(hdr,'Sum Sq.'));
cF  = find(strcmp(hdr,'F'));
cP  = find(strcmp(hdr,'Prob>F'));
SStot = tbl{strcmp(tbl(:,1),'Total'), cSS};
fprintf('\n=== ANOVA perdida (%s) - terminos ordenados por %% varianza ===\n', lbl);
fprintf('%-22s %12s %8s %12s %10s\n','Termino','SumSq','%%Var','F','p-value');
rows = 2:size(tbl,1)-2;
src=tbl(rows,1); SS=cell2mat(tbl(rows,cSS));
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
    ax=gca; yl=get(ax,'YTickLabel');
    yl=regexprep(yl,'(Hora|Dia|Sede|Meteo)=','');
    set(ax,'YTickLabel',yl,'FontSize',12);
    if numel(dims)>1; set(gcf,'Position',[100 100 560 520]);
    else;            set(gcf,'Position',[100 100 540 420]); end
    title(sprintf('Posthoc perdida %s (%.2f%% var)', nm, pct(j)));
    safe=strrep(nm,':','_x_');
    exportgraphics(gcf, fullfile(figd, sprintf('03_posthoc_%s.pdf', safe)),'ContentType','vector');
    done=done+1;
end
fprintf('\nPosthoc generado para %d terminos significativos.\n',done);

%% Cross-check MEDA parglm
try
    F = [double(hour) double(day) double(meteo) double(site)];
    [Tp,~] = parglm(ybest, F, 'model','interaction');
    fprintf('\n=== MEDA parglm (cross-check, permutacion) ===\n');
    disp(Tp);
catch ME
    fprintf('parglm aviso: %s\n', ME.message);
end

% medias por nivel de los factores clave para el texto
fprintf('\nPerdida media: seco=%.3f lluvia=%.3f %%\n', ...
    mean(y(meteo=='seco')), mean(y(meteo=='lluvia')));
fprintf('Perdida media: Enschede=%.3f Osnabruck=%.3f %%\n', ...
    mean(y(site=='Enschede')), mean(y(site=='Osnabr\xC3\xBcck')));
uS = categories(removecats(site));
for s=1:numel(uS); fprintf('  sede "%s": media=%.3f\n', uS{s}, mean(y(site==uS{s}))); end
fprintf('FIGURAS guardadas en %s\nLISTO perdida WetLinks.\n', figd);
