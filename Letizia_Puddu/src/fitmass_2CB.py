# ============================================================
# Fit of the mu+mu- invariant mass (Upsilon 1S, 2S, 3S)
# Python (PyROOT) translation of the macro fitmass_upsgbg.C
# ============================================================ 

import ROOT
from ROOT import RooFit
import math
import os

os.makedirs("results", exist_ok=True)

f = ROOT.TFile.Open("data/PbPb2025_upsilon_all_small.root")  # ntuple path 
oldtree = f.Get("tree")
ROOT.gROOT.cd()  # Keep the filtered tree in memory.
tree = oldtree.CopyTree("mum_PIDMU>0 && mup_PIDMU>0 && mup_PROBNNMU>0.99 && mum_PROBNNMU>0.99 && mum_PT>1000 && mup_PT>1000 && Ups_PT>300 && nFTClusters<30000")

N = tree.GetEntries()

MM = 10000.
WM = 1500.
DM1 = 80.
DM2 = 100.
DM3 = 120.

mean1 = 9460.
mean2 = 10023.
mean3 = 10355.

x = ROOT.RooRealVar("Ups_MASS", "Ups_MASS", 8000., 12000., "[MeV/c^{2}]")
data = ROOT.RooDataSet("mass", "Ups_MASS", ROOT.RooArgSet(x), RooFit.Import(tree))

# MODEL: fit to Opposite Sign (OS) data
d1 = ROOT.RooRealVar("d1", "d1", mean2 - mean1)
d2 = ROOT.RooRealVar("d2", "d2", mean3 - mean1)

mu1 = ROOT.RooRealVar("mu1", "mu1", mean1, mean1 - DM1, mean1 + DM1, "MeV/c^{2}")
mu2 = ROOT.RooFormulaVar("mu2", "mu2", "mu1+d1", ROOT.RooArgList(mu1, d1))
mu3 = ROOT.RooFormulaVar("mu3", "mu3", "mu1+d2", ROOT.RooArgList(mu1, d2))

width1 = ROOT.RooRealVar("width1", "width1", 34., 30., 70.)
width12 = ROOT.RooFormulaVar("width12", "width12", "width1*(2.)", ROOT.RooArgList(width1))
#width12 = ROOT.RooRealVar("width12", "width12", 60., 30., 80.)

width2 = ROOT.RooFormulaVar("width2", "width2", "width1*(10023./9460.)", ROOT.RooArgList(width1))
width22 = ROOT.RooFormulaVar("width22", "width22", "width12*(10023./9460.)", ROOT.RooArgList(width12))

width3 = ROOT.RooFormulaVar("width3", "width3", "width1*(10355./9460.)", ROOT.RooArgList(width1))
width32 = ROOT.RooFormulaVar("width32", "width32", "width12*(10355./9460.)", ROOT.RooArgList(width12))

a1 = ROOT.RooRealVar("a1", "", 2.)
a2 = ROOT.RooRealVar("a2", "", 2.)
a3 = ROOT.RooRealVar("a3", "", 2.)
a1_2 = ROOT.RooRealVar("a1_2", "", 2.) # second CB 
a2_2 = ROOT.RooRealVar("a2_2", "", 2.)
a3_2 = ROOT.RooRealVar("a3_2", "", 2.)

n1 = ROOT.RooRealVar("n1", "", 1.)
n2 = ROOT.RooRealVar("n2", "", 1.)
n3 = ROOT.RooRealVar("n3", "", 1.)
n1_2 = ROOT.RooRealVar("n1_2", "", 1.) # second CB 
n2_2= ROOT.RooRealVar("n2_2", "", 1.)
n3_2 = ROOT.RooRealVar("n3_2", "", 1.)

fCBU = ROOT.RooRealVar("fCBU", "fCBU", 0.5, 0.1, 1.)

myCB1 = ROOT.RooCBShape("CBMass1", "CBMass1", x, mu1, width1, a1, n1)
myCB1_2 = ROOT.RooCBShape("CBMass1_2", "CBMass1_2", x, mu1, width12, a1_2, n1_2)
myCB2 = ROOT.RooCBShape("CBMass2", "CBMass2", x, mu2, width2, a2, n2)
myCB2_2 = ROOT.RooCBShape("CBMass2_2", "CBMass2_2", x, mu2, width22, a2_2, n2_2)
myCB3 = ROOT.RooCBShape("CBMass3", "CBMass3", x, mu3, width3, a3, n3)
myCB3_2 = ROOT.RooCBShape("CBMass3_2", "CBMass3_2", x, mu3, width32, a3_2, n3_2)

sig_conv1 = ROOT.RooAddPdf("sig_conv1", "sig_conv1", ROOT.RooArgList(myCB1, myCB1_2), ROOT.RooArgList(fCBU))
sig_conv2 = ROOT.RooAddPdf("sig_conv2", "sig_conv2", ROOT.RooArgList(myCB2, myCB2_2), ROOT.RooArgList(fCBU))
sig_conv3 = ROOT.RooAddPdf("sig_conv3", "sig_conv3", ROOT.RooArgList(myCB3, myCB3_2), ROOT.RooArgList(fCBU))

Nsignal1 = ROOT.RooRealVar("Nsignal1", "Nsignal1", N / 2., 0, N)
Nsignal2 = ROOT.RooRealVar("Nsignal2", "Nsignal2", 0.1 * N, 0, N)
Nsignal3 = ROOT.RooRealVar("Nsignal3", "Nsignal3", 0.1 * N, 0, N)

sign1 = ROOT.RooExtendPdf("sign1", "sign1", sig_conv1, Nsignal1)
sign2 = ROOT.RooExtendPdf("sign2", "sign2", sig_conv2, Nsignal2)
sign3 = ROOT.RooExtendPdf("sign3", "sign3", sig_conv3, Nsignal3)

p = ROOT.RooRealVar("p", "p", -0.001, -0.01, 0.)
bkg = ROOT.RooExponential("bkg", "bkg", x, p)

Nbkg = ROOT.RooRealVar("Nbkg", "yield of background", N * 0.5, 0., N)
bkgn = ROOT.RooExtendPdf("bkgn", "bkgn", bkg, Nbkg)

model = ROOT.RooAddPdf("model", "signal and background", ROOT.RooArgList(sign1, sign2, sign3, bkgn))

# fit opposite sign
model.fitTo(data, RooFit.Strategy(1), RooFit.NumCPU(os.cpu_count() or 1), RooFit.Save(False))

can = ROOT.TCanvas("can", "", 1700, 1300)
plot_frame = x.frame(RooFit.Bins(40))
data.plotOn(plot_frame, RooFit.Name("data"), RooFit.MarkerSize(2))
model.plotOn(plot_frame, RooFit.Name("sign1"), RooFit.Components("sign1"), RooFit.LineColor(ROOT.kRed), RooFit.LineStyle(ROOT.kDashed), RooFit.LineStyle(5))
model.plotOn(plot_frame, RooFit.Name("sign2"), RooFit.Components("sign2"), RooFit.LineColor(ROOT.kGreen + 2), RooFit.LineStyle(ROOT.kDashed), RooFit.LineStyle(5))
model.plotOn(plot_frame, RooFit.Name("sign3"), RooFit.Components("sign3"), RooFit.LineColor(ROOT.kOrange), RooFit.LineStyle(ROOT.kDashed), RooFit.LineStyle(5))
model.plotOn(plot_frame, RooFit.Name("bkgn"), RooFit.Components("bkgn"), RooFit.LineColor(ROOT.kViolet), RooFit.LineStyle(7))
model.plotOn(plot_frame, RooFit.Name("model"), RooFit.LineColor(ROOT.kBlue), RooFit.LineStyle(1))

plot_frame.SetTitle("")
plot_frame.SetLabelOffset(0.005, "Y")
plot_frame.SetLabelSize(0.05, "XY")
plot_frame.GetXaxis().SetTitleSize(0.05)
plot_frame.GetYaxis().SetTitleSize(0.05)
plot_frame.SetTitleOffset(1, "Y")
plot_frame.SetXTitle("#it{m}(#mu^{#plus}#mu^{#minus}) [MeV/#it{c}^{2}]")
plot_frame.Draw()

params = ROOT.RooArgList()
params.add(a1)
params.add(n1)
params.add(a2)
params.add(n2)
params.add(a3)
params.add(n3)
params.add(a1_2)
params.add(n1_2)
params.add(a2_2)
params.add(n2_2)
params.add(a3_2)
params.add(n3_2)
params.add(width1)
params.add(width2)
params.add(width3)
params.add(width12)
params.add(width22)
params.add(width32)

nbkg = Nbkg.getVal()
ups1 = Nsignal1.getVal()
ups2 = Nsignal2.getVal()
ups3 = Nsignal3.getVal()

nbkg_err = Nbkg.getError()  #added
ups1_err = Nsignal1.getError()
ups2_err = Nsignal2.getError()
ups3_err = Nsignal3.getError()

m1 = mu1.getVal()
w1 = width1.getVal()

m1_err = mu1.getError()
w1_err = width1.getError()

w12_err = (2.) * w1_err
# w12_err = width12.getError()
w12 = width12.getVal()

# Note: SetOwnership(object, False) tells Python not to delete the object
txt11 = ROOT.TLatex(0.55, 0.65, "#mu(1S)= %.0f #pm %.0f [MeV/#it{c}^{2}]" % (m1, m1_err))
txt11.SetTextFont(132)
txt11.SetNDC()
txt11.SetTextSize(0.05)
plot_frame.addObject(txt11)
ROOT.SetOwnership(txt11, False)

txt111 = ROOT.TLatex(0.55, 0.6, "#sigma_{CB}(1S)= %.0f #pm %.0f [MeV/#it{c}^{2}]" % (w1, w1_err))
txt111.SetTextFont(132)
txt111.SetNDC()
txt111.SetTextSize(0.05)
plot_frame.addObject(txt111)
ROOT.SetOwnership(txt111, False)

txt1111 = ROOT.TLatex(0.55, 0.55, "#sigma_{CB_2}(1S)= %.0f #pm %.0f [MeV/#it{c}^{2}]" % (w12, w12_err))
txt1111.SetTextFont(132)
txt1111.SetNDC()
txt1111.SetTextSize(0.05)
plot_frame.addObject(txt1111)
ROOT.SetOwnership(txt1111, False)

txt1 = ROOT.TLatex(0.55, 0.5, "N_{signal}(1S) = %.0f #pm %.0f" % (ups1, ups1_err))
txt1.SetTextFont(132)
txt1.SetLineColor(2)
txt1.SetNDC()
txt1.SetTextSize(0.05)
plot_frame.addObject(txt1)
ROOT.SetOwnership(txt1, False)

txt2 = ROOT.TLatex(0.55, 0.45, "N_{signal}(2S) = %.0f #pm %.0f" % (ups2, ups2_err))
txt2.SetTextFont(132)
txt2.SetLineColor(2)
txt2.SetNDC()
txt2.SetTextSize(0.05)
plot_frame.addObject(txt2)
ROOT.SetOwnership(txt2, False)

txt3 = ROOT.TLatex(0.55, 0.4, "N_{signal}(3S) = %.0f #pm %.0f" % (ups3, ups3_err))
txt3.SetTextFont(132)
txt3.SetLineColor(2)
txt3.SetNDC()
txt3.SetTextSize(0.05)
plot_frame.addObject(txt3)
ROOT.SetOwnership(txt3, False)

txt4 = ROOT.TLatex(0.55, 0.85, "LHCb Unofficial")
txt4.SetTextFont(132)
txt4.SetLineColor(2)
txt4.SetNDC()
txt4.SetTextSize(0.05)
plot_frame.addObject(txt4)
ROOT.SetOwnership(txt4, False)

txt5 = ROOT.TLatex(0.55, 0.80, "#sqrt{#it{s}_{NN}} = 5.36 TeV PbPb 2025")
txt5.SetTextFont(132)
txt5.SetLineColor(2)
txt5.SetNDC()
txt5.SetTextSize(0.05)
plot_frame.addObject(txt5)
ROOT.SetOwnership(txt5, False)

txt6 = ROOT.TLatex(0.18, 0.9, "nFTClusters<30000")
txt6.SetTextFont(132)
txt6.SetNDC()
txt6.SetTextSize(0.04)
plot_frame.addObject(txt6)
ROOT.SetOwnership(txt6, False)


# Legend

leg = ROOT.TLegend(0.145, 0.18, 0.3, 0.4)
leg.SetBorderSize(0)
leg.SetTextSize(0.05)
leg.SetTextFont(132)
leg.SetLineColor(1)
leg.SetLineStyle(1)
leg.SetLineWidth(1)
leg.SetFillColor(0)
leg.SetFillStyle(1001)

entry = leg.AddEntry("data", "Data", "lp")
entry = leg.AddEntry("sign1", "#it{#Upsilon}(1S) signal", "l")
entry = leg.AddEntry("sign2", "#it{#Upsilon}(2S) signal", "l")
entry = leg.AddEntry("sign3", "#it{#Upsilon}(3S) signal", "l")
entry = leg.AddEntry("bkgn", "Background", "l")
entry = leg.AddEntry("model", "Total", "l")

leg.Draw()
plot_frame.addObject(leg)
ROOT.SetOwnership(leg, False)


# Pull

hpull = plot_frame.pullHist("data", "model")
hpull.SetTitle("")
hpull.SetMarkerStyle(20)
hpull.SetLineWidth(0)
hpull.GetXaxis().SetLabelSize(0)
hpull.GetYaxis().SetLabelSize(0.15)
hpull.GetXaxis().SetRangeUser(8000, 12000)
hpull.SetMinimum(-3.5)
hpull.SetMaximum(3.5)
hpull.GetYaxis().SetNdivisions(5, 0, 0)
hpull.GetYaxis().SetLabelOffset(0.01)
hpull.GetYaxis().SetLabelSize(0.3)
hpull.GetYaxis().SetTitleSize(0.3)
hpull.GetYaxis().SetTitleOffset(0.13)
hpull.GetYaxis().SetTitle("#Delta/#sigma")
hpull.SetDrawOption("p")


# Pull pad

pad1 = ROOT.TPad("pad1", "pad1", 0., 0.85, 1., 0.98)
pad1.SetTopMargin(0.1)
pad1.SetBottomMargin(0.)
pad1.Draw()
pad1.cd()
hpull.Draw()


# Main pad

can.cd()

pad2 = ROOT.TPad("pad2", "pad2", 0., 0., 1., 0.85)
pad2.SetTopMargin(0.)
pad2.SetBottomMargin(0.12)
pad2.Draw()
pad2.cd()

plot_frame.Draw()


r2 = ups2 / ups1
r3 = ups3 / ups1
err_r2 = r2 * math.sqrt((ups2_err / ups2) ** 2 + (ups1_err / ups1) ** 2)
err_r3 = r3 * math.sqrt((ups3_err / ups3) ** 2 + (ups1_err / ups1) ** 2)

print(" #it{#Upsilon}(1S) yield = ", ups1, " +- ", ups1_err)
print(" #it{#Upsilon}(2S) yield = ", ups2, " +- ", ups2_err)
print(" #it{#Upsilon}(3S) yield = ", ups3, " +- ", ups3_err)

print("ratio N2/N1 = ", r2, "+/-", err_r2)
print("ratio N3/N1 = ", r3, "+/-", err_r3)


floatPars = model.getParameters(data).selectByAttrib("Constant", False)
nFitParam = floatPars.getSize()
chi2red = plot_frame.chiSquare("model", "data", nFitParam)

print(" chi2/ndf OS = ", chi2red)

# significance 1S
signif_1 = ups1 / math.sqrt(ups1 + nbkg)

dS_d_ups1 = (0.5 * ups1 + nbkg) / ((ups1 + nbkg)**1.5)
dS_d_nbkg = -(0.5 * ups1) / ((ups1 + nbkg)**1.5)

err_signif_1 = math.sqrt( (dS_d_ups1 * ups1_err)**2 + (dS_d_nbkg * nbkg_err)**2 )

# significance 2S
signif_2 = ups2 / math.sqrt(ups2 + nbkg)

dS_d_ups2 = (0.5 * ups2 + nbkg) / ((ups2 + nbkg)**1.5)
dS_d_nbkg = -(0.5 * ups2) / ((ups2 + nbkg)**1.5)

err_signif_2 = math.sqrt( (dS_d_ups2 * ups2_err)**2 + (dS_d_nbkg * nbkg_err)**2 )

# significance 3S
signif_3 = ups3 / math.sqrt(ups3 + nbkg)

dS_d_ups3 = (0.5 * ups3 + nbkg) / ((ups3 + nbkg)**1.5)
dS_d_nbkg = -(0.5 * ups3) / ((ups3 + nbkg)**1.5)

err_signif_3 = math.sqrt( (dS_d_ups3 * ups3_err)**2 + (dS_d_nbkg * nbkg_err)**2 )


out = open("results/result.txt", "w") #write a txt with fit results

out.write("N(Ups_1S) = " +str(ups1)     + " +- " + str(ups1_err) + "\n")
out.write("N(Ups_2S) = " +str(ups2)     + " +- " + str(ups2_err) + "\n")
out.write("N(Ups_3S) = " +str(ups3)     + " +- " + str(ups3_err) + "\n")
out.write("R(2S/1S) = "  + str(r2)      + " +- " + str(err_r2)   + "\n")
out.write("R(3S/1S) = "  + str(r3)      + " +- " + str(err_r3)   + "\n")
out.write("chi2/ndf = "  + str(chi2red) + "\n")
out.write("significance_1S = " + str(signif_1) + " +- " + str(err_signif_1) + "\n")
out.write("significance_2S = " + str(signif_2) + " +- " + str(err_signif_2) + "\n")
out.write("significance_3S = " + str(signif_3) + " +- " + str(err_signif_3) + "\n")
out.write("background = "  + str(nbkg) + " +- " + str(nbkg_err) + "\n")

out.close()

can.SaveAs("results/fitmass.pdf") #save the plot as a pdf
can.Close()
