#scan WITHOUT cut at nFTClusters<30000
import ROOT
import os 

os.makedirs("results", exist_ok=True)

mup_m_PIDMU = [0, 1, 2, 3, 4, 5]
mup_m_PT = [700, 800, 900, 1000, 1100, 1200, 1300, 1400, 1500]

# mup(m)_PIDMU>0
sign_PID_0 = [0.8083188072169366, 0.9036744481269119, 0.9875276334064949, 
          1.131456087470323, 1.2671836234425853, 1.4911486329699966, 
          1.6774215170233546, 1.9056361616175395, 2.1536107189045377]
bkg_PID_0 = [74578.33958224638, 71977.13281020478, 67760.34423743017, 
         63949.447138823154, 60616.96587946961, 56773.94023927476, 
         52935.59573653769, 48912.17015457809, 44660.11960232982]
err_sign_PID_0 = [0.2885108362677933, 0.28840865775647356, 0.2892737746276488,
                  0.29098889641233433, 0.29258581885300994, 0.29498984067108347,
                  0.2976008809504256, 0.29988816515787603, 0.30295804068580123]

# mup(m)_PIDMU>1
sign_PID_1 = [2.2240108193561614, 2.3308780634980946, 2.271678164272004,
              2.3751959190205385, 2.4847922096803154, 2.58268281080888,
              2.7717895764501175, 2.7734463786724293, 2.74588425383447]
bkg_PID_1 = [30303.751142540714, 29428.864784211943, 27934.0610068699,
             26544.705844520846, 25350.434139626763, 23950.464394670675,
             22503.523841713086, 21006.58031893853, 19330.82673208426]
err_sign_PID_1 = [0.30593875430571327, 0.3068195145104735, 0.30684981379026066,
                  0.30830711499629104, 0.31003491242336423, 0.31160964178885936, 
                  0.3151668296942038, 0.28007234626432864, 0.2653753623836244]

# mup(m)_PIDMU>2
sign_PID_2 = [2.431734194371158, 2.657678974721725, 2.4586867191084867,
              2.718218958258913, 2.7622179600876566, 2.560087132296046,
              2.6889967961848953, 2.835891033486325, 3.2925717152500154]
bkg_PID_2 = [14251.492544230248, 13864.332383552313, 13354.204470357383,
             12808.769620627994, 12346.616293730398, 11814.095983375324,
             11163.044064342708, 10481.807172816156, 9695.692690337584]
err_sign_PID_2 = [0.26795443269063585, 0.25733398832950933, 0.2661783865061036, 
                  0.30403199739997705, 0.30548832862158815, 0.27042599058278705,
                  0.2768245315411424, 0.2810900819122662, 0.3082933323598242]

# mup(m)_PIDMU>3
sign_PID_3 = [2.8598453638211128, 2.8837410371121472, 2.909327511441568,
              3.1577859938055983, 3.1562585522669027, 3.2597324365246436,
              2.9767460038193008, 2.9974671193138303, 3.210728147991788]
bkg_PID_3 = [6779.7663287656715, 6654.352470207131, 6424.012971666745,
             6219.996529696929, 6020.457633234864, 5804.027677218413, 
             5555.144527194267, 5254.898012933367, 4871.003905268808]
err_sign_PID_3 = [0.3063452891706114, 0.3069086790477627, 0.3080781634202608,
                  0.3432707328501401, 0.34474942250414403, 0.33416458169441654,
                  0.3145578173105416, 0.31691655496190557, 0.3249787685346369]

# mup(m)_PIDMU>4
sign_PID_4 = [2.6838500334579027, 2.7232822536855874, 2.278402194973247, 
              2.7507625664218014, 2.7791622836731635, 2.748657912682696, 
              2.7737319169388424, 2.761337062859205, 2.9438559229695]
bkg_PID_4 = [2960.2399939314028, 2916.0870613698853, 2966.245120690839, 
             2745.775351671639, 2655.4763102948477, 2560.771225559289,
             2458.5260482655535, 2349.2250857769113, 2189.083770032782]
err_sign_PID_4 = [0.32734158498824945, 0.3286317197396516, 1.9281097838961132,
                  0.3312900232383432, 0.33376566655853307, 0.33432169162856007,
                  0.3367255908901245, 0.0, 0.3472226635290715]

# mup(m)_PIDMU>5
sign_PID_5 = [2.138863205066383, 2.176190259892823, 2.144033055414834,
              2.1713579520836905, 2.1441232687279945, 2.128300871697497,
              2.256416991446814, 2.2875077590405364, 2.3169127106880447]
bkg_PID_5 = [1101.9039040324972, 1085.7514536496665, 1047.8724489887886, 
             1025.687586773499, 991.6269665037241, 960.4992229764014,
             925.5998637685967, 884.1275275661502, 832.6102159867994]
err_sign_PID_5 = [0.33252696371807405, 0.3342961335223017, 0.3338673646663304,
                  0.3350407913198247, 0.33399316905412424, 0.33411990609207004, 
                  0.3571932253348145, 0.3602381701132446, 0.34949656089696385]


# other lists to work more easily with for loops
signs = [sign_PID_0, sign_PID_1, sign_PID_2, sign_PID_3, sign_PID_4, sign_PID_5]
errs  = [err_sign_PID_0, err_sign_PID_1, err_sign_PID_2, err_sign_PID_3, err_sign_PID_4, err_sign_PID_5]
bkgs  = [bkg_PID_0, bkg_PID_1, bkg_PID_2, bkg_PID_3, bkg_PID_4, bkg_PID_5]


# file.txt
out = open("results/results_without_cut.txt", "w")

for pid in range(6):
    out.write(f"mup(m)_PIDMU > {pid}\n")
    out.write(f"mup(m)_PT [MeV]   | Significance 1S             | Background\n")
    out.write("\n")
    
    for i in range(len(mup_m_PT)):
        # combine value and error with "+-"
        sig_and_err = f"{signs[pid][i]:.8f} +- {errs[pid][i]:.8f}"
        
        out.write(f"{mup_m_PT[i]:<17} | {sig_and_err:<27} | {bkgs[pid][i]:.6f}\n")
    out.write("\n\n") 

for i in range(len(mup_m_PT)):
    pt = mup_m_PT[i]
    
    out.write(f"mup(m)_PT > {pt} MeV\n")
    out.write(f"mup(m)_PIDMU      | Significance 1S             | Background\n")
    out.write("\n")
    
    for pid in range(6):
        sig_and_err = f"{signs[pid][i]:.8f} +- {errs[pid][i]:.8f}"
        out.write(f"{pid:<17} | {sig_and_err:<27} | {bkgs[pid][i]:.6f}\n")
    
    out.write("\n\n") 

out.close()


# plots with fixed PIDMU
for pid in range(6):
    c = ROOT.TCanvas(f"c{pid}", f"PIDMU>{pid}", 800, 600)
    
    g = ROOT.TGraphErrors()
    for i in range(len(mup_m_PT)):
        g.SetPoint(i, mup_m_PT[i], signs[pid][i])
        g.SetPointError(i, 0, errs[pid][i])

    g.SetTitle(";mup(m)_PT [MeV];Significance #Upsilon(1S)")
    g.SetMarkerStyle(20)
    g.SetMarkerSize(1.5)
    g.SetMarkerColor(ROOT.kBlue)
    g.SetLineColor(ROOT.kBlue)
    g.SetLineWidth(2)

    g.GetXaxis().SetTitleSize(0.045)
    g.GetYaxis().SetTitleSize(0.045)
    g.GetXaxis().SetLabelSize(0.04)
    g.GetYaxis().SetLabelSize(0.04)
    g.GetYaxis().SetTitleOffset(1.2)

    g.Draw("APL")

    leg = ROOT.TLegend(0.1, 0.77, 0.45, 0.92)
    leg.SetBorderSize(0)
    leg.SetTextSize(0.045)
    leg.SetTextFont(132)
    leg.SetFillStyle(0)
    leg.AddEntry(g, f"mup(m)_PIDMU>{pid}", "")
    leg.Draw()

    c.SaveAs(f"results/significance_PIDMU{pid}.pdf")

# plots with fixed PT
for i in range(len(mup_m_PT)):
    pt = mup_m_PT[i]
    
    c = ROOT.TCanvas(f"canvas_PT_{pt}", f"PT = {pt} MeV", 800, 600)
    
    g = ROOT.TGraphErrors()
    
    for pid in range(6):
        g.SetPoint(pid, mup_m_PIDMU[pid], signs[pid][i])
        g.SetPointError(pid, 0, errs[pid][i]) # 0 = no error on X

    g.SetTitle(f";mup(m)_PIDMU;Significance #Upsilon(1S)")
    
    g.SetMarkerStyle(20)
    g.SetMarkerSize(1.5)
    g.SetMarkerColor(ROOT.kRed)
    g.SetLineColor(ROOT.kRed)
    g.SetLineWidth(2)

    g.GetXaxis().SetTitleSize(0.045)
    g.GetYaxis().SetTitleSize(0.045)
    g.GetXaxis().SetLabelSize(0.04)
    g.GetYaxis().SetLabelSize(0.04)
    g.GetYaxis().SetTitleOffset(1.2)

    # Force the X-axis ticks to display integer values only (0, 1, 2...)
    g.GetXaxis().SetNdivisions(6, 0, 0) 

    g.Draw("APL")

    leg = ROOT.TLegend(0.1, 0.77, 0.45, 0.92)
    leg.SetBorderSize(0)
    leg.SetTextSize(0.045)
    leg.SetTextFont(132)
    leg.SetFillStyle(0)
    
    leg.AddEntry(g, f"mup(m)_PT > {pt} [MeV]", "")
    leg.Draw()

    c.SaveAs(f"results/significance_PT{pt}.pdf")