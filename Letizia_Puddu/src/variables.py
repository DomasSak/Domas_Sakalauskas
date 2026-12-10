import sys
import os
import ROOT

os.makedirs("results", exist_ok=True)

# mup_PT
f_mup_PT_data = ROOT.TFile.Open("data/PbPb2025_upsilon_all_small.root")
tree_mup_PT_data = f_mup_PT_data.Get("tree")

f_mup_PT_MC = ROOT.TFile.Open("data/PbPb2025_upsilon1s_veloopen_MC_small.root")
tree_mup_PT_MC = f_mup_PT_MC.Get("tree")

c_mup_PT = ROOT.TCanvas("c_mup_PT", "mup_PT", 1000, 600)


tree_mup_PT_data.Draw("mup_PT>>h_mup_PT_data(100,0,25000)", "")
h_mup_PT_data = ROOT.gDirectory.Get("h_mup_PT_data") 

tree_mup_PT_MC.Draw("mup_PT>>h_mup_PT_mc(100,0,25000)", "")
h_mup_PT_mc = ROOT.gDirectory.Get("h_mup_PT_mc")


h_mup_PT_data.Scale(1.0 / h_mup_PT_data.Integral())
h_mup_PT_mc.Scale(1.0 / h_mup_PT_mc.Integral())


h_mup_PT_data.SetLineColor(ROOT.kBlue)
h_mup_PT_data.SetLineWidth(2)
h_mup_PT_data.SetStats(0) 

h_mup_PT_mc.SetLineColor(ROOT.kRed)
h_mup_PT_mc.SetLineWidth(2)


h_mup_PT_data.Draw("HIST") 
h_mup_PT_mc.Draw("HIST SAME")

h_mup_PT_data.GetXaxis().SetTitle("p_{T} [MeV/c]")
h_mup_PT_data.GetYaxis().SetTitle("counts")


leg = ROOT.TLegend(0.70, 0.75, 0.88, 0.88)
leg.SetBorderSize(0)
leg.SetTextSize(0.05)
leg.SetTextFont(132)
leg.AddEntry(h_mup_PT_data, "Data", "l") 
leg.AddEntry(h_mup_PT_mc, "MC", "l")
leg.Draw()


c_mup_PT.Update()
c_mup_PT.SaveAs("results/mup_PT.pdf")
c_mup_PT.Close()


# mum_PT
f_mum_PT_data = ROOT.TFile.Open("data/PbPb2025_upsilon_all_small.root")
tree_mum_PT_data = f_mum_PT_data.Get("tree")

f_mum_PT_MC = ROOT.TFile.Open("data/PbPb2025_upsilon1s_veloopen_MC_small.root")
tree_mum_PT_MC = f_mum_PT_MC.Get("tree")

c_mum_PT = ROOT.TCanvas("c_mum_PT", "mum_PT", 1000, 600)


tree_mum_PT_data.Draw("mum_PT>>h_mum_PT_data(100,0,25000)", "")
h_mum_PT_data = ROOT.gDirectory.Get("h_mum_PT_data") 

tree_mum_PT_MC.Draw("mum_PT>>h_mum_PT_mc(100,0,25000)", "")
h_mum_PT_mc = ROOT.gDirectory.Get("h_mum_PT_mc")


h_mum_PT_data.Scale(1.0 / h_mum_PT_data.Integral())
h_mum_PT_mc.Scale(1.0 / h_mum_PT_mc.Integral())


h_mum_PT_data.SetLineColor(ROOT.kBlue)
h_mum_PT_data.SetLineWidth(2)
h_mum_PT_data.SetStats(0) 

h_mum_PT_mc.SetLineColor(ROOT.kRed)
h_mum_PT_mc.SetLineWidth(2)


h_mum_PT_data.Draw("HIST") 
h_mum_PT_mc.Draw("HIST SAME")

h_mum_PT_data.GetXaxis().SetTitle("p_{T} [MeV/c]")
h_mum_PT_data.GetYaxis().SetTitle("counts")


leg = ROOT.TLegend(0.70, 0.75, 0.88, 0.88)
leg.SetBorderSize(0)
leg.SetTextSize(0.05)
leg.SetTextFont(132)
leg.AddEntry(h_mum_PT_data, "Data", "l") 
leg.AddEntry(h_mum_PT_mc, "MC", "l")
leg.Draw()


c_mum_PT.Update()
c_mum_PT.SaveAs("results/mum_PT.pdf")
c_mum_PT.Close()


# mup_P
f_mup_P_data = ROOT.TFile.Open("data/PbPb2025_upsilon_all_small.root")
tree_mup_P_data = f_mup_P_data.Get("tree")

f_mup_P_MC = ROOT.TFile.Open("data/PbPb2025_upsilon1s_veloopen_MC_small.root")
tree_mup_P_MC = f_mup_P_MC.Get("tree")

c_mup_P = ROOT.TCanvas("c_mup_P", "mup_P", 1000, 600)


tree_mup_P_data.Draw("mup_P>>h_mup_P_data(100,0,50000)", "")
h_mup_P_data = ROOT.gDirectory.Get("h_mup_P_data") 

tree_mup_P_MC.Draw("mup_P>>h_mup_P_mc(100,0,50000)", "")
h_mup_P_mc = ROOT.gDirectory.Get("h_mup_P_mc")


h_mup_P_data.Scale(1.0 / h_mup_P_data.Integral())
h_mup_P_mc.Scale(1.0 / h_mup_P_mc.Integral())


h_mup_P_data.SetLineColor(ROOT.kBlue)
h_mup_P_data.SetLineWidth(2)
h_mup_P_data.SetStats(0) 

h_mup_P_mc.SetLineColor(ROOT.kRed)
h_mup_P_mc.SetLineWidth(2)


h_mup_P_data.Draw("HIST") 
h_mup_P_mc.Draw("HIST SAME")

h_mup_P_data.GetXaxis().SetTitle("p [MeV/c]")
h_mup_P_data.GetYaxis().SetTitle("counts")


leg = ROOT.TLegend(0.70, 0.75, 0.88, 0.88)
leg.SetBorderSize(0)
leg.SetTextSize(0.05)
leg.SetTextFont(132)
leg.AddEntry(h_mup_P_data, "Data", "l") 
leg.AddEntry(h_mup_P_mc, "MC", "l")
leg.Draw()


c_mup_P.Update()
c_mup_P.SaveAs("results/mup_P.pdf")
c_mup_P.Close()


# mum_P
f_mum_P_data = ROOT.TFile.Open("data/PbPb2025_upsilon_all_small.root")
tree_mum_P_data = f_mum_P_data.Get("tree")

f_mum_P_MC = ROOT.TFile.Open("data/PbPb2025_upsilon1s_veloopen_MC_small.root")
tree_mum_P_MC = f_mum_P_MC.Get("tree")

c_mum_P = ROOT.TCanvas("c_mum_P", "mum_P", 1000, 600)


tree_mum_P_data.Draw("mum_P>>h_mum_P_data(100,0,200000)", "")
h_mum_P_data = ROOT.gDirectory.Get("h_mum_P_data") 

tree_mum_P_MC.Draw("mum_P>>h_mum_P_mc(100,0,200000)", "")
h_mum_P_mc = ROOT.gDirectory.Get("h_mum_P_mc")


h_mum_P_data.Scale(1.0 / h_mum_P_data.Integral())
h_mum_P_mc.Scale(1.0 / h_mum_P_mc.Integral())


h_mum_P_data.SetLineColor(ROOT.kBlue)
h_mum_P_data.SetLineWidth(2)
h_mum_P_data.SetStats(0) 

h_mum_P_mc.SetLineColor(ROOT.kRed)
h_mum_P_mc.SetLineWidth(2)


h_mum_P_data.Draw("HIST") 
h_mum_P_mc.Draw("HIST SAME")

h_mum_P_data.GetXaxis().SetTitle("p [MeV/c]")
h_mum_P_data.GetYaxis().SetTitle("counts")


leg = ROOT.TLegend(0.70, 0.75, 0.88, 0.88)
leg.SetBorderSize(0)
leg.SetTextSize(0.05)
leg.SetTextFont(132)
leg.AddEntry(h_mum_P_data, "Data", "l") 
leg.AddEntry(h_mum_P_mc, "MC", "l")
leg.Draw()


c_mum_P.Update()
c_mum_P.SaveAs("results/mum_P.pdf")
c_mum_P.Close()


# mup_PIDMU
f_mup_PIDMU_data = ROOT.TFile.Open("data/PbPb2025_upsilon_all_small.root")
tree_mup_PIDMU_data = f_mup_PIDMU_data.Get("tree")

f_mup_PIDMU_MC = ROOT.TFile.Open("data/PbPb2025_upsilon1s_veloopen_MC_small.root")
tree_mup_PIDMU_MC = f_mup_PIDMU_MC.Get("tree")

c_mup_PIDMU = ROOT.TCanvas("c_mup_PIDMU", "mup_PIDMU", 1000, 600)


tree_mup_PIDMU_data.Draw("mup_PIDMU>>h_mup_PIDMU_data(100, 0, 16)", "")
h_mup_PIDMU_data = ROOT.gDirectory.Get("h_mup_PIDMU_data") 

tree_mup_PIDMU_MC.Draw("mup_PIDMU>>h_mup_PIDMU_mc(100, 0, 16)", "")
h_mup_PIDMU_mc = ROOT.gDirectory.Get("h_mup_PIDMU_mc")


h_mup_PIDMU_data.Scale(1.0 / h_mup_PIDMU_data.Integral())
h_mup_PIDMU_mc.Scale(1.0 / h_mup_PIDMU_mc.Integral())


h_mup_PIDMU_data.SetLineColor(ROOT.kBlue)
h_mup_PIDMU_data.SetLineWidth(2)
h_mup_PIDMU_data.SetStats(0) 

h_mup_PIDMU_mc.SetLineColor(ROOT.kRed)
h_mup_PIDMU_mc.SetLineWidth(2)


h_mup_PIDMU_data.Draw("HIST") 
h_mup_PIDMU_mc.Draw("HIST SAME")

h_mup_PIDMU_data.GetXaxis().SetTitle("PID")
h_mup_PIDMU_data.GetYaxis().SetTitle("counts")


leg = ROOT.TLegend(0.70, 0.75, 0.88, 0.88)
leg.SetBorderSize(0)
leg.SetTextSize(0.05)
leg.SetTextFont(132)
leg.AddEntry(h_mup_PIDMU_data, "Data", "l") 
leg.AddEntry(h_mup_PIDMU_mc, "MC", "l")
leg.Draw()


c_mup_PIDMU.Update()
c_mup_PIDMU.SaveAs("results/mup_PIDMU.pdf")
c_mup_PIDMU.Close()


# mum_PIDMU
f_mum_PIDMU_data = ROOT.TFile.Open("data/PbPb2025_upsilon_all_small.root")
tree_mum_PIDMU_data = f_mum_PIDMU_data.Get("tree")

f_mum_PIDMU_MC = ROOT.TFile.Open("data/PbPb2025_upsilon1s_veloopen_MC_small.root")
tree_mum_PIDMU_MC = f_mum_PIDMU_MC.Get("tree")

c_mum_PIDMU = ROOT.TCanvas("c_mum_PIDMU", "mum_PIDMU", 1000, 600)


tree_mum_PIDMU_data.Draw("mum_PIDMU>>h_mum_PIDMU_data(100, 0, 16)", "")
h_mum_PIDMU_data = ROOT.gDirectory.Get("h_mum_PIDMU_data") 

tree_mum_PIDMU_MC.Draw("mum_PIDMU>>h_mum_PIDMU_mc(100, 0, 16)", "")
h_mum_PIDMU_mc = ROOT.gDirectory.Get("h_mum_PIDMU_mc")


h_mum_PIDMU_data.Scale(1.0 / h_mum_PIDMU_data.Integral())
h_mum_PIDMU_mc.Scale(1.0 / h_mum_PIDMU_mc.Integral())


h_mum_PIDMU_data.SetLineColor(ROOT.kBlue)
h_mum_PIDMU_data.SetLineWidth(2)
h_mum_PIDMU_data.SetStats(0) 

h_mum_PIDMU_mc.SetLineColor(ROOT.kRed)
h_mum_PIDMU_mc.SetLineWidth(2)


h_mum_PIDMU_data.Draw("HIST") 
h_mum_PIDMU_mc.Draw("HIST SAME")

h_mum_PIDMU_data.GetXaxis().SetTitle("PID")
h_mum_PIDMU_data.GetYaxis().SetTitle("counts")


leg = ROOT.TLegend(0.70, 0.75, 0.88, 0.88)
leg.SetBorderSize(0)
leg.SetTextSize(0.05)
leg.SetTextFont(132)
leg.AddEntry(h_mum_PIDMU_data, "Data", "l") 
leg.AddEntry(h_mum_PIDMU_mc, "MC", "l")
leg.Draw()


c_mum_PIDMU.Update()
c_mum_PIDMU.SaveAs("results/mum_PIDMU.pdf")
c_mum_PIDMU.Close()

# mup_PROBNNMU
f_mup_PROBNNMU_data = ROOT.TFile.Open("data/PbPb2025_upsilon_all_small.root")
tree_mup_PROBNNMU_data = f_mup_PROBNNMU_data.Get("tree")

f_mup_PROBNNMU_MC = ROOT.TFile.Open("data/PbPb2025_upsilon1s_veloopen_MC_small.root")
tree_mup_PROBNNMU_MC = f_mup_PROBNNMU_MC.Get("tree")

c_mup_PROBNNMU = ROOT.TCanvas("c_mup_PROBNNMU", "mup_PROBNNMU", 1000, 600)


tree_mup_PROBNNMU_data.Draw("mup_PROBNNMU>>h_mup_PROBNNMU_data(50,0,1)", "")
h_mup_PROBNNMU_data = ROOT.gDirectory.Get("h_mup_PROBNNMU_data") 

tree_mup_PROBNNMU_MC.Draw("mup_PROBNNMU>>h_mup_PROBNNMU_mc(50,0,1)", "")
h_mup_PROBNNMU_mc = ROOT.gDirectory.Get("h_mup_PROBNNMU_mc")


h_mup_PROBNNMU_data.Scale(1.0 / h_mup_PROBNNMU_data.Integral())
h_mup_PROBNNMU_mc.Scale(1.0 / h_mup_PROBNNMU_mc.Integral())


h_mup_PROBNNMU_data.SetLineColor(ROOT.kBlue)
h_mup_PROBNNMU_data.SetLineWidth(2)
h_mup_PROBNNMU_data.SetStats(0) 

h_mup_PROBNNMU_mc.SetLineColor(ROOT.kRed)
h_mup_PROBNNMU_mc.SetLineWidth(2)

h_mup_PROBNNMU_data.SetMaximum(1.025) 


h_mup_PROBNNMU_data.Draw("HIST") 
h_mup_PROBNNMU_mc.Draw("HIST SAME")

h_mup_PROBNNMU_data.GetXaxis().SetTitle("PROBNN")
h_mup_PROBNNMU_data.GetYaxis().SetTitle("counts")


leg = ROOT.TLegend(0.70, 0.75, 0.88, 0.88)
leg.SetBorderSize(0)
leg.SetTextSize(0.05)
leg.SetTextFont(132)
leg.AddEntry(h_mup_PROBNNMU_data, "Data", "l") 
leg.AddEntry(h_mup_PROBNNMU_mc, "MC", "l")
leg.Draw()

c_mup_PROBNNMU.SetLogy()

c_mup_PROBNNMU.Update()
c_mup_PROBNNMU.SaveAs("results/mup_PROBNNMU.pdf")
c_mup_PROBNNMU.Close()


# mum_PROBNNMU
f_mum_PROBNNMU_data = ROOT.TFile.Open("data/PbPb2025_upsilon_all_small.root")
tree_mum_PROBNNMU_data = f_mum_PROBNNMU_data.Get("tree")

f_mum_PROBNNMU_MC = ROOT.TFile.Open("data/PbPb2025_upsilon1s_veloopen_MC_small.root")
tree_mum_PROBNNMU_MC = f_mum_PROBNNMU_MC.Get("tree")

c_mum_PROBNNMU = ROOT.TCanvas("c_mum_PROBNNMU", "mum_PROBNNMU", 1000, 600)


tree_mum_PROBNNMU_data.Draw("mum_PROBNNMU>>h_mum_PROBNNMU_data(50,0,1)", "")
h_mum_PROBNNMU_data = ROOT.gDirectory.Get("h_mum_PROBNNMU_data") 

tree_mum_PROBNNMU_MC.Draw("mum_PROBNNMU>>h_mum_PROBNNMU_mc(50,0,1)", "")
h_mum_PROBNNMU_mc = ROOT.gDirectory.Get("h_mum_PROBNNMU_mc")


h_mum_PROBNNMU_data.Scale(1.0 / h_mum_PROBNNMU_data.Integral())
h_mum_PROBNNMU_mc.Scale(1.0 / h_mum_PROBNNMU_mc.Integral())


h_mum_PROBNNMU_data.SetLineColor(ROOT.kBlue)
h_mum_PROBNNMU_data.SetLineWidth(2)
h_mum_PROBNNMU_data.SetStats(0) 

h_mum_PROBNNMU_mc.SetLineColor(ROOT.kRed)
h_mum_PROBNNMU_mc.SetLineWidth(2)

h_mum_PROBNNMU_data.SetMaximum(1.025) 


h_mum_PROBNNMU_data.Draw("HIST") 
h_mum_PROBNNMU_mc.Draw("HIST SAME")

h_mum_PROBNNMU_data.GetXaxis().SetTitle("PROBNN")
h_mum_PROBNNMU_data.GetYaxis().SetTitle("counts")


leg = ROOT.TLegend(0.70, 0.75, 0.88, 0.88)
leg.SetBorderSize(0)
leg.SetTextSize(0.05)
leg.SetTextFont(132)
leg.AddEntry(h_mum_PROBNNMU_data, "Data", "l") 
leg.AddEntry(h_mum_PROBNNMU_mc, "MC", "l")
leg.Draw()

c_mum_PROBNNMU.SetLogy()

c_mum_PROBNNMU.Update()
c_mum_PROBNNMU.SaveAs("results/mum_PROBNNMU.pdf")
c_mum_PROBNNMU.Close()


# Ups_PT
f_ups_PT_data = ROOT.TFile.Open("data/PbPb2025_upsilon_all_small.root")
tree_ups_PT_data = f_ups_PT_data.Get("tree")

f_ups_PT_MC = ROOT.TFile.Open("data/PbPb2025_upsilon1s_veloopen_MC_small.root")
tree_ups_PT_MC = f_ups_PT_MC.Get("tree")

c_ups_PT = ROOT.TCanvas("c_ups_PT", "ups_PT", 1000, 600)


tree_ups_PT_data.Draw("Ups_PT>>h_ups_PT_data(100,0,25000)", "")
h_ups_PT_data = ROOT.gDirectory.Get("h_ups_PT_data") 

tree_ups_PT_MC.Draw("Upsilon1S_PT>>h_ups_PT_mc(100,0,25000)", "")
h_ups_PT_mc = ROOT.gDirectory.Get("h_ups_PT_mc")


h_ups_PT_data.Scale(1.0 / h_ups_PT_data.Integral())
h_ups_PT_mc.Scale(1.0 / h_ups_PT_mc.Integral())


h_ups_PT_data.SetLineColor(ROOT.kBlue)
h_ups_PT_data.SetLineWidth(2)
h_ups_PT_data.SetStats(0) 

h_ups_PT_mc.SetLineColor(ROOT.kRed)
h_ups_PT_mc.SetLineWidth(2)

h_ups_PT_data.SetMaximum(0.045) 

h_ups_PT_data.Draw("HIST") 
h_ups_PT_mc.Draw("HIST SAME")

h_ups_PT_data.GetXaxis().SetTitle("p_{T}(#Upsilon) [MeV/c]")
h_ups_PT_data.GetYaxis().SetTitle("counts")


leg = ROOT.TLegend(0.70, 0.75, 0.88, 0.88)
leg.SetBorderSize(0)
leg.SetTextSize(0.05)
leg.SetTextFont(132)
leg.AddEntry(h_ups_PT_data, "Data", "l") 
leg.AddEntry(h_ups_PT_mc, "MC", "l")
leg.Draw()


c_ups_PT.Update()
c_ups_PT.SaveAs("results/ups_PT.pdf")
c_ups_PT.Close()


# Ups_P
f_ups_P_data = ROOT.TFile.Open("data/PbPb2025_upsilon_all_small.root")
tree_ups_P_data = f_ups_P_data.Get("tree")

f_ups_P_MC = ROOT.TFile.Open("data/PbPb2025_upsilon1s_veloopen_MC_small.root")
tree_ups_P_MC = f_ups_P_MC.Get("tree")

c_ups_P = ROOT.TCanvas("c_ups_P", "ups_P", 1000, 600)


tree_ups_P_data.Draw("Ups_P>>h_ups_P_data(100,0,500000)", "")
h_ups_P_data = ROOT.gDirectory.Get("h_ups_P_data") 

tree_ups_P_MC.Draw("Upsilon1S_P>>h_ups_P_mc(100,0,500000)", "")
h_ups_P_mc = ROOT.gDirectory.Get("h_ups_P_mc")


h_ups_P_data.Scale(1.0 / h_ups_P_data.Integral())
h_ups_P_mc.Scale(1.0 / h_ups_P_mc.Integral())


h_ups_P_data.SetLineColor(ROOT.kBlue)
h_ups_P_data.SetLineWidth(2)
h_ups_P_data.SetStats(0) 

h_ups_P_mc.SetLineColor(ROOT.kRed)
h_ups_P_mc.SetLineWidth(2)

h_ups_P_data.SetMaximum(0.046) 

h_ups_P_data.Draw("HIST") 
h_ups_P_mc.Draw("HIST SAME")

h_ups_P_data.GetXaxis().SetTitle("p(#Upsilon) [MeV/c]")
h_ups_P_data.GetYaxis().SetTitle("counts")


leg = ROOT.TLegend(0.70, 0.75, 0.88, 0.88)
leg.SetBorderSize(0)
leg.SetTextSize(0.05)
leg.SetTextFont(132)
leg.AddEntry(h_ups_P_data, "Data", "l") 
leg.AddEntry(h_ups_P_mc, "MC", "l")
leg.Draw()


c_ups_P.Update()
c_ups_P.SaveAs("results/ups_P.pdf")
c_ups_P.Close()


if sys.stdin.isatty():
    input("Press Enter to exit. ")
