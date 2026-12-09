import os
import math
import ROOT
from array import array

os.makedirs("results", exist_ok=True)

lhcbFont = 132
 
#  ------------------------------------------------------------------
# OUR VALUES (PbPb 2025)

# nominal - here you put the values you get from the nominal fit
n1_nom = 452.68981441294034
err_n1_nom = 45.992707354140975
n2_nom = 59.86210293819427
err_n2_nom = 15.878246020844497
n3_nom = 12.7794085332729
err_n3_nom = 12.280869671060795

# sys signal - here you put the values you get from the fit with 2CB -> width12 = 2*width1
n1_sig = 474.0678794276081                          
err_n1_sig = 29.748699932769057
n2_sig = 62.87081822331086
err_n2_sig = 15.7189641669862
n3_sig = 13.986594627978882
err_n3_sig = 12.770323820262902

# sys background - here you put the values you get from the fit with Cheby or Bern once we decide which one to use
n1_bkg = 420.4204473374876                        # Chebychev         p0 = ROOT.RooRealVar("p0", "p0", 0., -2., 2.)
err_n1_bkg = 27.64712203792712                    #                   p1 = ROOT.RooRealVar("p1", "p1", 0., -1., 1.)
n2_bkg = 53.43475907184207
err_n2_bkg = 14.535233326505935
n3_bkg = 13.861520802598323
err_n3_bkg = 11.809910937962883

# ------------------------------------------------------------------
# VALUES FROM THE OTHER SYSTEMS

pp2 = 0.253   # proton-proton 2S/1S, and so on with the same logic
pp3 = 0.127

pO2 = 0.207
pO3 = 0.069

OO2 = 0.126
OO3 = 0.058

pPb2 = 0.216
pPb3 = 0.097

err_pp2 = 0.002
err_pp3 = 0.001

err_pO2 = 0.030
err_pO3 = 0.022

err_pPb2 = 0.019
err_pPb3 = 0.017

err_OO2 = 0.024
err_OO3 = 0.020


# ------------------------------------------------------------------
# ratios and their errors
# r = n2/n1  ->  err_r = sqrt( (err_n2/n1)^2 + (n2*err_n1/n1^2)^2 )
# ------------------------------------------------------------------

# nominal
r2_nom = n2_nom / n1_nom
err_r2_nom = math.sqrt((err_n2_nom / n1_nom)**2 + (n2_nom * err_n1_nom / n1_nom**2)**2)

r3_nom = n3_nom / n1_nom
err_r3_nom = math.sqrt((err_n3_nom / n1_nom)**2 + (n3_nom * err_n1_nom / n1_nom**2)**2)

# sys signal
r2_sig = n2_sig / n1_sig
err_r2_sig = math.sqrt((err_n2_sig / n1_sig)**2 + (n2_sig * err_n1_sig / n1_sig**2)**2)

r3_sig = n3_sig / n1_sig
err_r3_sig = math.sqrt((err_n3_sig / n1_sig)**2 + (n3_sig * err_n1_sig / n1_sig**2)**2)

# sys background
r2_bkg = n2_bkg / n1_bkg
err_r2_bkg = math.sqrt((err_n2_bkg / n1_bkg)**2 + (n2_bkg * err_n1_bkg / n1_bkg**2)**2)

r3_bkg = n3_bkg / n1_bkg
err_r3_bkg = math.sqrt((err_n3_bkg / n1_bkg)**2 + (n3_bkg * err_n1_bkg / n1_bkg**2)**2)

# ------------------------------------------------------------------
# systematic uncertainty = difference w.r.t. nominal, summed in quadrature (sig+bkg)
# ------------------------------------------------------------------
syst_r2 = math.sqrt((r2_sig - r2_nom)**2 + (r2_bkg - r2_nom)**2)
syst_r3 = math.sqrt((r3_sig - r3_nom)**2 + (r3_bkg - r3_nom)**2)

# ------------------------------------------------------------------
# total uncertainty = stat (+) syst 
# ------------------------------------------------------------------
tot_err_r2 = math.sqrt(err_r2_nom**2 + syst_r2**2)
tot_err_r3 = math.sqrt(err_r3_nom**2 + syst_r3**2)

print("========== PbPb 2025 ==========")
print("2S/1S =", r2_nom, "+-", err_r2_nom, "(stat) +-", syst_r2, "(syst)")
print("3S/1S =", r3_nom, "+-", err_r3_nom, "(stat) +-", syst_r3, "(syst)")

# ------------------------------------------------------------------
# systematic signal and systematic background -> formula: sys = (n_nom - n_alt) *100 /n_nom
# ------------------------------------------------------------------

sys_sig_1s = abs(n1_nom - n1_sig)*100 / n1_nom
sys_sig_2s = abs(n2_nom - n2_sig)*100 / n2_nom
sys_sig_3s = abs(n3_nom - n3_sig)*100 / n3_nom

sys_bkg_1s = abs(n1_nom - n1_bkg)*100 / n1_nom
sys_bkg_2s = abs(n2_nom - n2_bkg)*100 / n2_nom
sys_bkg_3s = abs(n3_nom - n3_bkg)*100 / n3_nom

print("\n=============== Systematics ===============")
print(f"Sys Signal: 1S={sys_sig_1s:.2f}%, 2S={sys_sig_2s:.2f}%, 3S={sys_sig_3s:.2f}%")
print(f"Sys Bkg:    1S={sys_bkg_1s:.2f}%, 2S={sys_bkg_2s:.2f}%, 3S={sys_bkg_3s:.2f}%")

output_file = "results/systematics.txt"
with open(output_file, "w") as f_out:
    f_out.write("================== Systematics ==================\n\n")
    #f_out.write("-"*50 + "\n")
    f_out.write(f"{'':<15} | {'1S':<8} | {'2S':<8} | {'3S':<8}\n")
    f_out.write("-" * 49 + "\n")
    str_sig_1s = f"{sys_sig_1s:.2f} %"
    str_sig_2s = f"{sys_sig_2s:.2f} %"
    str_sig_3s = f"{sys_sig_3s:.2f} %"
    f_out.write(f"{'Sys Signal':<15} | {str_sig_1s:<8} | {str_sig_2s:<8} | {str_sig_3s:<8}\n")
    str_bkg_1s = f"{sys_bkg_1s:.2f} %"
    str_bkg_2s = f"{sys_bkg_2s:.2f} %"
    str_bkg_3s = f"{sys_bkg_3s:.2f} %"
    f_out.write(f"{'Sys Background':<15} | {str_bkg_1s:<8} | {str_bkg_2s:<8} | {str_bkg_3s:<8}\n")

print(f"\nSaved table to {output_file}")

# ------------------------------------------------------------------
# PbPb point in the plot (total error; to show only stat use err_r2_nom and err_r3_nom)
# ------------------------------------------------------------------
PbPb2_25 = r2_nom
err_PbPb2_25 = tot_err_r2 
PbPb3_25 = r3_nom
err_PbPb3_25 = tot_err_r3

# ------------------------------------------------------------------
# Plot
# ------------------------------------------------------------------
ROOT.gROOT.SetBatch(True)       # do not open the canvas window
ROOT.gStyle.SetOptStat(0)
ROOT.gStyle.SetEndErrorSize(4)
os.makedirs("results/plots", exist_ok=True)

x = array("d", [1, 2.3, 12.8, 6.6, 340])   # <N_coll>: pp, pO, OO, pPb, PbPb
y2 = array("d", [pp2, pO2, OO2, pPb2, PbPb2_25])
y3 = array("d", [pp3, pO3, OO3, pPb3, PbPb3_25])
ey2 = array("d", [err_pp2, err_pO2, err_OO2, err_pPb2, err_PbPb2_25])
ey3 = array("d", [err_pp3, err_pO3, err_OO3, err_pPb3, err_PbPb3_25])
ex = array("d", [0, 0, 0, 0, 0])

#Look of the plots
g2 = ROOT.TGraphErrors(5, x, y2, ex, ey2)
g2.SetMarkerStyle(20)
g2.SetMarkerColor(ROOT.kBlue + 1)
g2.SetLineColor(ROOT.kBlue + 1)
g2.SetMarkerSize(1.4)
g2.SetLineWidth(2)

g3 = ROOT.TGraphErrors(5, x, y3, ex, ey3)
g3.SetMarkerStyle(20)
g3.SetMarkerColor(ROOT.kRed + 1)
g3.SetLineColor(ROOT.kRed + 1)
g3.SetMarkerSize(1.4)
g3.SetLineWidth(2)

#open square around the point --> uncertainty
g2box = ROOT.TGraphErrors(5, x, y2, ex, ey2)
g2box.SetMarkerStyle(25)
g2box.SetMarkerColor(ROOT.kBlue + 1)
g2box.SetLineColor(ROOT.kBlue + 1)
g2box.SetMarkerSize(1.8)

g3box = ROOT.TGraphErrors(5, x, y3, ex, ey3)
g3box.SetMarkerStyle(25)
g3box.SetMarkerColor(ROOT.kRed + 1)
g3box.SetLineColor(ROOT.kRed + 1)
g3box.SetMarkerSize(1.8)

can = ROOT.TCanvas("can", "", 1700, 1300)
can.SetLeftMargin(0.14)
can.SetBottomMargin(0.12)
can.SetTopMargin(0.05)
can.SetRightMargin(0.05)
can.SetLogx()

frame = ROOT.TH2F("frame", "", 100, 0.7, 500, 100, 0, 0.32)
frame.GetXaxis().SetTitle("#LT#it{N}_{coll}#GT")
frame.GetXaxis().SetTitleSize(0.05)
frame.GetXaxis().SetLabelSize(0.05)
frame.GetXaxis().SetTitleFont(132)
frame.GetXaxis().SetLabelFont(132)
frame.GetXaxis().SetMoreLogLabels()
frame.GetXaxis().SetNoExponent()
frame.GetYaxis().SetTitle("N(#it{#Upsilon}(#it{n}S)) / N(#it{#Upsilon}(1S))")
frame.GetYaxis().SetTitleSize(0.05)
frame.GetYaxis().SetLabelSize(0.05)
frame.GetYaxis().SetTitleFont(132)
frame.GetYaxis().SetLabelFont(132)
frame.GetYaxis().SetTitleOffset(1.3)
frame.Draw()

g2box.Draw("P SAME")
g2.Draw("P SAME")
g3box.Draw("P SAME")
g3.Draw("P SAME")

# system labels (at the real x values)
lab = ROOT.TLatex()
lab.SetTextFont(132)
lab.SetTextSize(0.04)
lab.SetTextAlign(22)
lab.DrawLatex(1, 0.012, "#it{pp}")
lab.DrawLatex(2.3, 0.012, "#it{p}O")
lab.DrawLatex(6.6, 0.012, "#it{p}Pb")
lab.DrawLatex(12.8, 0.012, "OO")
lab.DrawLatex(340, 0.008, "PbPb")

txt4 = ROOT.TLatex(0.55, 0.88, "LHCb Unofficial")
txt4.SetTextFont(132)
txt4.SetNDC()
txt4.SetTextSize(0.05)
txt4.Draw()

txt5 = ROOT.TLatex(0.55, 0.83, "#sqrt{#it{s}_{NN}} = 5.36 TeV PbPb 2025")
txt5.SetTextFont(132)
txt5.SetNDC()
txt5.SetTextSize(0.05)
txt5.Draw()

leg = ROOT.TLegend(0.6, 0.65, 0.9, 0.80)
leg.SetBorderSize(0)
leg.SetFillStyle(0)
leg.SetTextFont(132)
leg.SetTextSize(0.05)
leg.AddEntry(g2, "#it{#Upsilon}(2S)/#it{#Upsilon}(1S)", "ep")
leg.AddEntry(g3, "#it{#Upsilon}(3S)/#it{#Upsilon}(1S)", "ep")
leg.Draw()

can.RedrawAxis()
can.SaveAs("results/UpsilonRatios.pdf")
can.Close()
