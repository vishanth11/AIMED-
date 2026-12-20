%------------------------------------------------------------------------% 
%//////////////// analytical model for SiC MOSFETs ///////////////% 
%------------------------------------------------------------------------%  

function turn_on_120K 
  
%------------------------------------------------------------------------% 
%                   parameters and operating conditions                  % 
%------------------------------------------------------------------------% 
% unit 
p=1*10^-12; % unit 
n=1*10^-9; % unit 
  
% operating conditions 
V_in=250; 
I_in=5;  
R_g=10.068; 
R_int=14; 
R_eq=R_g+R_int;
V_GH=14.5; % gate high voltage

 
% parasitics 
L_p1=25.11557*n; 
L_p2=68.62152*n;
L_12=12.55859*n;
L_d=4.3659*n; 
L_s=3.435*n;
L_ks=7.574*n;
L_g=1.64123*n+11.364*n+8.84577*n;
L_gate=L_g+L_ks;
L_loop=L_p1+L_p2+2*L_s+2*L_d+L_12;

% transfer characteristics
filename='GateThresholdVoltage1'; 
   
xlrange1='A1:A87'; % Tj
xlrange2='B1:B87'; % Vth
  
DataCap_Tj=xlsread(filename,xlrange1); % Tj
DataCap_Vth=xlsread(filename,xlrange2); % Vth 

% Curve fitting: 
Vth=fit(DataCap_Tj,DataCap_Vth,'poly2');

Tj=25;
k1=0.101569230769231;
k2=0.00176569230769231;
k3=-4.33846153846154E-6;
k4=3.25772927847346;
k5=-0.011582862254025;
k6=4.93476446034585E-5;
a=k1+k2*Tj+k3*Tj.^2;
b=k4+k5*Tj+k6*Tj.^2;
V_th=Vth(Tj);

%Rds
k7=0.000109762242780562;
k8=-0.00324224894876771;
k9=0.0255122898686259;
k10=-0.0321161914093532;
k11=0.965346545890839;
k12=-7.25270092003275;
k13=3.49014635002541;
k14=-107.508004387442;
k15=901.21293716814;

R_loop_on=(2.60730+0.08742+2.258+2.70412+2.258+0.08742+9.08595)*10^-3;

k16=0.878039736878853;
k17=-0.000702836547311745;
k18=2.0089345516401E-5;
k19=2.52769656611869;
k20=-0.00711554125579737;
k21=2.86516521639392E-5;
k22=2.5430664811088;
k23=0.000147435127991415;
k24=-4.97043742831574E-6;
f=k16+k17*Tj+k18*Tj.^2;
V_th_bd=k19+k20*Tj+k21*Tj.^2;
g=k22+k23*Tj+k24*Tj.^2;
  
%------------------------------------------------------------------------% 
%                 curve fitting of C_rss, C_iss, and C_oss               % 
%                               Unit: pF                                 % 
%------------------------------------------------------------------------% 
%----------------  data:   denote the data from measurement -------------%  
%----------------  C_rss:   function of C_rss --> C_rss(x)  -------------% 
%----------------  C_iss:   function of C_iss --> C_iss(x)  -------------% 
%----------------  C_oss:   function of C_oss --> C_oss(x)  -------------%  
%------------------------------------------------------------------------% 
  
% read data 
filename3='capacitance3'; 
  
xlrange7='G1:G189'; % Vds 
xlrange8='H1:H189'; % Ciss 
  
xlrange3='A1:A192'; % Vds 
xlrange4='B1:B192'; % Crss 
  
xlrange5='D1:D208'; % Vds
xlrange6='E1:E208'; % Coss 
  
  
DataCap_iss_V=xlsread(filename3,xlrange7); % Vds 
DataCap_iss=xlsread(filename3,xlrange8); % Ciss
  
DataCap_rss_V=xlsread(filename3,xlrange3); % Vds 
DataCap_rss=xlsread(filename3,xlrange4); % Crss 
  
DataCap_oss_V=xlsread(filename3,xlrange5); % Vds 
DataCap_oss=xlsread(filename3,xlrange6); % Cds 
  
% Curve fitting: 
f1=fittype('330./[(1+v./Vb).^r]+1.21','dependent','f1','independent','v','coefficients',{'Vb','r',});
opts = fitoptions( 'Method', 'NonlinearLeastSquares' );
opts.Display = 'Off';
opts.StartPoint = [0.392227019534168 0.655477890177557];
C_rss=fit(DataCap_rss_V,DataCap_rss,f1,opts); 
f2=fittype('1200./[(1+v./Vb).^r]+52','dependent','f2','independent','v','coefficients',{'Vb','r',});
opts = fitoptions( 'Method', 'NonlinearLeastSquares' );
opts.Display = 'Off';
opts.StartPoint = [0.0318328463774207 0.27692298496089];
C_oss=fit(DataCap_oss_V,DataCap_oss,f2,opts); 
f3=fittype('278./[(1+v./Vb).^r]+1380','dependent','f3','independent','v','coefficients',{'Vb','r',});
opts = fitoptions( 'Method', 'NonlinearLeastSquares' );
opts.Display = 'Off';
opts.StartPoint = [0.959492426392903 0.655740699156587];
C_iss=fit(DataCap_iss_V,DataCap_iss,f3,opts);

%------------------------------------------------------------------------% 
%                     solving equations of single switch                 % 
%------------------------------------------------------------------------% 
%----------------------- time:   vector of time      --------------------% 
%----------------------- var:    matrix of variables --------------------% 
%----------------------- t_step: time step           --------------------%  
%------------------------------------------------------------------------% 
  
t_step=100*p; % time step 100 ps-->can be changed based on speed and accuracy 
  
% define time interval for the first iteration 
t_ini=0; % initial time 
t_end=t_step; % end time  
t_extend=t_end+t_step; % dummy time for ode45 
        % x1  x2  x3 x4  x5     x6 
        % ich vgs id vds vdiode ig 
var_ini=[0 -4 0 254.5 -4.5 0]; % initial values of turn-on transition 
m_1=1; % index 
var(m_1,:)=var_ini; % solution register 
time(m_1)=t_ini; % time register 
%------------------------------------------------------------------------% 
%                            solving stageI                              % 
%------------------------------------------------------------------------% 
while var(m_1,2)<V_th % period ends condition 
    [T,X]=ode45(@stageI,[t_ini t_end t_extend],var_ini); % solve one point 
    % update index and initial values 
    m_1=m_1+1; 
    var_ini=X(2,:); 
    t_ini=t_ini+t_step; 
    % update registers 
    var(m_1,:)=var_ini; 
    time(m_1)=t_ini; 
    % update time to be solved the next iteration 
    t_end=t_end+t_step; 
    t_extend=t_extend+t_step; 
end 
%------------------------------------------------------------------------% 
%                           solving stageII                              % 
%------------------------------------------------------------------------% 
m_2=m_1;
while var(m_2,3)<I_in % period ends condition 
    [T,X]=ode45(@stageII,[t_ini t_end t_extend],var_ini); % solve one point 
    % update index and initial values 
    m_2=m_2+1; 
    var_ini=X(2,:); 
    t_ini=t_ini+t_step; 
    % update registers 
    var(m_2,:)=var_ini; 
    time(m_2)=t_ini; 
    % update time to be solved the next iteration 
    t_end=t_end+t_step; 
    t_extend=t_extend+t_step;
end
%------------------------------------------------------------------------% 
%                           solving stageIII                             % 
%------------------------------------------------------------------------%
m_3=m_2;
while var(m_3,5)<-3.06 % period ends condition; vds=0 is more accurate 
    [T,X]=ode45(@stageIII,[t_ini t_end t_extend],var_ini);% solve one point 
    % update index and initial values 
    m_3=m_3+1; 
    var_ini=X(2,:); 
    t_ini=t_ini+t_step; 
    % update registers 
    var(m_3,:)=var_ini; 
    time(m_3)=t_ini; 
    % update time to be solved the next iteration 
    t_end=t_end+t_step; 
    t_extend=t_extend+t_step; 
end 
%------------------------------------------------------------------------% 
%                           solving stageIV                              % 
%------------------------------------------------------------------------% 
m_4=m_3; 
%var_ini=var_ini(2:6); 
while var(m_4,3)>var(m_4-1,3)
    %var(m_4,4)>var(m_4,1)*((k7*var(m_4,2).^2+k8*var(m_4,2)+k9)*Tj.^2+(k10*var(m_4,2).^2+k11*var(m_4,2)+k12)*Tj+k13*var(m_4,2).^2+k14*var(m_4,2)+k15)*10^-3
    [T,X]=ode45(@stageIV,[t_ini t_end t_extend],var_ini);% solve one point 
    % update index and initial values 
    m_4=m_4+1; 
    var_ini=X(2,:); 
    t_ini=t_ini+t_step; 
    % update registers 
    %var(m_4,:)=[var_ini(2),var_ini(1:5)];
    var(m_4,:)=var_ini; 
    time(m_4)=t_ini; 
    % update time to be solved the next iteration 
    t_end=t_end+t_step; 
    t_extend=t_extend+t_step; 
end
%------------------------------------------------------------------------% 
%                           solving stageV                              % 
%------------------------------------------------------------------------% 
m_5=m_4; 
%var_ini=var_ini(2:6); 
while var(m_5,4)>var(m_5,1)*((k7*var(m_5,2).^2+k8*var(m_5,2)+k9)*Tj.^2+(k10*var(m_5,2).^2+k11*var(m_5,2)+k12)*Tj+k13*var(m_5,2).^2+k14*var(m_5,2)+k15)*10^-3
    %var(m_5,3)>var(m_5-1,3)
    %var(m_5,1)<a*(var(m_5,2)-V_th)^b 
    %var(m_5,4)>var(m_5,2)-V_th % total time is set to 100ns 
    [T,X]=ode45(@stageV,[t_ini t_end t_extend],var_ini);% solve one point 
    % update index and initial values 
    m_5=m_5+1; 
    var_ini=X(2,:); 
    t_ini=t_ini+t_step; 
    % update registers 
    %var(m_5,:)=[var_ini(2),var_ini(1:5)];
    var(m_5,:)=var_ini; 
    time(m_5)=t_ini; 
    % update time to be solved the next iteration 
    t_end=t_end+t_step; 
    t_extend=t_extend+t_step; 
end 
%------------------------------------------------------------------------% 
%                           solving stageVI                              % 
%------------------------------------------------------------------------% 
m_6=m_5; 
var_ini=var_ini(2:6); 
while t_end<100*n 
    %var(m_6,3)>I_in  % total time is set to 100ns
    [T,X]=ode45(@stageVI,[t_ini t_end t_extend],var_ini);% solve one point 
    % update index and initial values 
    m_6=m_6+1; 
    var_ini=X(2,:); 
    t_ini=t_ini+t_step; 
    % update registers 
    var(m_6,:)=[var_ini(2),var_ini(1:5)];
    %var(m_6,:)=var_ini; 
    time(m_6)=t_ini; 
    % update time to be solved the next iteration 
    t_end=t_end+t_step; 
    t_extend=t_extend+t_step; 
end
  
% extract waveforms 
i_ch=var(:,1); 
v_gs=var(:,2); 
i_d=var(:,3); 
v_ds=var(:,4);
v_diode=var(:,5);
i_g=var(:,6);
power=i_ch.*v_ds; 
%------------------------------------------------------------------------% 
  
  
  
%------------------------------------------------------------------------% 
%                         average of turn-on energy                      % 
%------------------------------------------------------------------------% 
%---------------------- E_on: turn-on switching loss --------------------% 
%------------- vds goes to zero; no need to consider ringing ------------% 
%--------------------------------- unit: J ------------------------------% 
%------------------------------------------------------------------------% 
E_on=trapz(time(1:m_2),power(1:m_2)); % stage I to III
%------------------------------------------------------------------------% 

  
  
  
%------------------------------------------------------------------------% 
%                 describing equations for each stage                    % 
%------------------------------------------------------------------------% 
%---------------------------- x1 --> ich    -----------------------------% 
%---------------------------- x2 --> vgs    -----------------------------% 
%---------------------------- x3 --> id     -----------------------------% 
%---------------------------- x4 --> vds    -----------------------------% 
%---------------------------- x5 --> vdiode -----------------------------% 
%---------------------------- x6 --> ig     -----------------------------% 
%------------------------------------------------------------------------% 
  
  
%------------------------------------------------------------------------% 
%                        equations of stageI                             % 
%------------------------------------------------------------------------% 
    % stage I: delay period 
    function dxdt=stageI(t,x)  
        dxdt=zeros(6,1); % a column vector 
         
        dxdt(1)=0; 
        dxdt(2)=x(6)/(C_iss(x(4))*p); 
        dxdt(3)=0; 
        dxdt(4)=0; 
        dxdt(5)=0; 
        dxdt(6)=V_GH/L_gate-1/L_gate*x(2)-R_eq/L_gate*x(6); 
    end 
%------------------------------------------------------------------------% 
%                        equations of stageII                            % 
%------------------------------------------------------------------------% 
    % stage II: current rising period
    
    function dxdt=stageII(t,x)  
        dxdt=zeros(6,1); % a column vector 
  
        C_gd=C_rss(x(4))*p; % simplified notation of C_gd 
        C_is=C_iss(x(4))*p; 
        C_os=C_oss(x(4))*p-10*p;
        C_diode=C_oss(abs(x(5)))*p;
        den1=C_is*C_os-C_gd^2; % denominator type 1 
        %den2=L_gate*L_loop-L_cm^2; % denominator type 2 
         
        dxdt(1)=-a*b*C_gd*(x(2)-V_th)^(b-1)/den1*x(1)+a*b*C_gd*(x(2)-V_th)^(b-1)/den1*x(3)+a*b*C_os*(x(2)-V_th)^(b-1)/den1*x(6); 
        dxdt(2)=-C_gd/den1*x(1)+C_gd/den1*x(3)+C_os/den1*x(6); 
        dxdt(3)=1/L_loop*V_in-1/L_loop*x(4)-1/L_loop*x(5)-R_loop_on/L_loop*x(3); 
        dxdt(4)=-C_is/den1*x(1)+C_is/den1*x(3)+C_gd/den1*x(6);
        dxdt(5)=-I_in/C_diode+1/C_diode*x(3)+f/C_diode*(-x(5)-V_th_bd)^g;
        dxdt(6)=(V_GH-x(2)-R_eq*x(6))/L_gate; 
    end 
%------------------------------------------------------------------------% 
%                        equations of stageIII                           % 
%------------------------------------------------------------------------% 
    % stage III: voltage falling period 
    function dxdt=stageIII(t,x)  
        dxdt=zeros(6,1); % a column vector 
         
        C_gd=C_rss(x(4))*p; % simplified notation of C_gd
        C_is=C_iss(x(4))*p; 
        C_os=C_oss(x(4))*p;
        C_diode=C_oss(abs(x(5)))*p;
        %R_s=79;
        %C_diode=85*p;

        den1=C_is*C_os-C_gd^2; % denominator type 1 
        %den2=2*L_gate*L_loop-L_cm^2; % denominator type 2 
         
        dxdt(1)=-a*b*C_gd*(x(2)-V_th)^(b-1)/den1*x(1)+a*b*C_gd*(x(2)-V_th)^(b-1)/den1*x(3)+a*b*C_os*(x(2)-V_th)^(b-1)/den1*x(6); 
        dxdt(2)=-C_gd/den1*x(1)+C_gd/den1*x(3)+C_os/den1*x(6); 
        dxdt(3)=(V_in-x(4)-x(5)-R_loop_on*x(3))/L_loop;  
        dxdt(4)=-C_is/den1*x(1)+C_is/den1*x(3)+C_gd/den1*x(6);
        %dxdt(5)=-I_in/C_diode+1/C_diode*x(3)+R_s*(V_in-x(4)-x(5)-R_loop_on*x(3))/L_loop;
        dxdt(5)=-I_in/C_diode+1/C_diode*x(3)+f/C_diode*(-x(5)-V_th_bd)^g;
        dxdt(6)=(V_GH-x(2)-R_eq*x(6))/L_gate;
    end 
%------------------------------------------------------------------------% 
%                        equations of stageIV                            % 
%------------------------------------------------------------------------% 
    % stage IV: reverse period 
    function dxdt=stageIV(t,x)  
        dxdt=zeros(6,1); % a column vector 

        C_gd=C_rss(x(4))*p; % simplified notation of C_gd
        C_is=C_iss(x(4))*p; 
        C_os=C_oss(x(4))*p;
        C_diode=C_oss(abs(x(5)))*p;
        %R_s=5;
        %C_diode=85*p;

        den1=C_is*C_os-C_gd^2; % denominator type 1 
        %den2=2*L_gate*L_loop-L_cm^2; % denominator type 2 
      
        dxdt(1)=-a*b*C_gd*(x(2)-V_th)^(b-1)/den1*x(1)+a*b*C_gd*(x(2)-V_th)^(b-1)/den1*x(3)+a*b*C_os*(x(2)-V_th)^(b-1)/den1*x(6);
        dxdt(2)=-C_gd/den1*x(1)+C_gd/den1*x(3)+C_os/den1*x(6); 
        dxdt(3)=(V_in-x(4)-x(5)-R_loop_on*x(3))/L_loop;
        dxdt(4)=-C_is/den1*x(1)+C_is/den1*x(3)+C_gd/den1*x(6);
        %dxdt(5)=-I_in/C_diode+1/C_diode*x(3)+R_s*(V_in-x(4)-x(5)-R_loop_on*x(3))/L_loop;
        dxdt(5)=-I_in/C_diode+1/C_diode*x(3); 
        dxdt(6)=(V_GH-x(2)-R_eq*x(6))/L_gate; 
    end 
%------------------------------------------------------------------------% 
%                        equations of stageV                            % 
%------------------------------------------------------------------------% 
    % stage IV: reverse period 
    function dxdt=stageV(t,x)
        dxdt=zeros(6,1); % a column vector 

        C_gd=C_rss(abs(x(4)))*p; % simplified notation of C_gd
        C_is=C_iss(abs(x(4)))*p; 
        C_os=C_oss(abs(x(4)))*p;
        C_diode=C_oss(x(5))*p;
        %R_s=5;
        %C_diode=51*p;

        den1=C_is*C_os-C_gd^2; % denominator type 1 
        %den2=2*L_gate*L_loop-L_cm^2; % denominator type 2 
      
        dxdt(1)=-a*b*C_gd*(x(2)-V_th)^(b-1)/den1*x(1)+a*b*C_gd*(x(2)-V_th)^(b-1)/den1*x(3)+a*b*C_os*(x(2)-V_th)^(b-1)/den1*x(6);
        dxdt(2)=-C_gd/den1*x(1)+C_gd/den1*x(3)+C_os/den1*x(6); 
        dxdt(3)=(V_in-x(4)-x(5)-R_loop_on*x(3))/L_loop;
        dxdt(4)=-C_is/den1*x(1)+C_is/den1*x(3)+C_gd/den1*x(6);
        %dxdt(5)=-I_in/C_diode+1/C_diode*x(3)+R_s*(V_in-x(4)-x(5)-R_loop_on*x(3))/L_loop;
        dxdt(5)=-I_in/C_diode+1/C_diode*x(3); 
        dxdt(6)=(V_GH-x(2)-R_eq*x(6))/L_gate; 
    end 
%------------------------------------------------------------------------% 
%                        equations of stageVI                            % 
%------------------------------------------------------------------------% 
    % stage V: ringing period 
    function dxdt=stageVI(t,x)  
        dxdt=zeros(5,1); % a column vector 

        C_gd=C_rss(x(3))*p; % simplified notation of C_gd
        C_is=C_iss(x(3))*p; 
        C_os=C_oss(x(3))*p;
        C_diode=C_oss(x(4))*p;
        Rds2=((k7*x(1).^2+k8*x(1)+k9)*Tj.^2+(k10*x(1).^2+k11*x(1)+k12)*Tj+k13*x(1).^2+k14*x(1)+k15)*10^-3;
        %Rds2=(c+d*x(1)+e*x(1).^2)*10^-3;
        R_s=1;
        %C_diode=51*p;

        den1=C_is*C_os-C_gd^2; % denominator type 1 
        %den2=2*L_gate*L_loop-L_cm^2; % denominator type 2 
         

        dxdt(1)=(C_gd/den1*x(2)-C_gd/den1*x(3)/Rds2+C_os/den1*x(5));
        dxdt(2)=(V_in-x(3)-x(4)-R_loop_on*x(2))/L_loop;
        dxdt(3)=C_is/den1*x(2)-C_is/den1*x(3)/Rds2+C_gd/den1*x(5);
        dxdt(4)=-I_in/C_diode+1/C_diode*x(2)+R_s*(V_in-x(3)-x(4)-R_loop_on*x(2))/L_loop;
        %dxdt(4)=-I_in/C_diode+1/C_diode*x(2); 
        dxdt(5)=(V_GH-x(1)-R_eq*x(5))/L_gate;
    end 

    m_1
    m_2
    m_3
    m_4
    m_5
    m_6
   
end