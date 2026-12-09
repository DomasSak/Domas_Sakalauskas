import ROOT

# mup_PT
f_mup_PT_data = ROOT.TFile.Open("data/PbPb2025_upsilon_all_small.root")
tree_mup_PT_data = f_mup_PT_data.Get("tree")

f_mup_PT_MC = ROOT.TFile.Open("data/PbPb2025_upsilon1s_veloopen_MC_small.root")
tree_mup_PT_MC = f_mup_PT_MC.Get("tree")

c_mup_PT = ROOT.TCanvas("c_mup_PT", "mup_PT", 1000, 600)


tree_mup_PT_data.Draw("mup_PT>>h_mup_PT_data(100,0,15100)", "")
h_mup_PT_data = ROOT.gDirectory.Get("h_mup_PT_data") 

tree_mup_PT_MC.Draw("mup_PT>>h_mup_PT_mc(100,0,15100)", "")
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


leg = ROOT.TLegend(0.68, 0.75, 0.88, 0.88)
leg.SetBorderSize(0)
leg.SetTextSize(0.05)
leg.SetTextFont(132)
leg.AddEntry(h_mup_PT_data, "Data", "l") 
leg.AddEntry(h_mup_PT_mc, "MC", "l")
leg.Draw()

c_mup_PT.Update()

line_mup_PT = ROOT.TLine(1000, c_mup_PT.GetUymin(), 1000, c_mup_PT.GetUymax())
line_mup_PT.SetLineColor(ROOT.kBlack)
line_mup_PT.SetLineStyle(2)
line_mup_PT.SetLineWidth(2)
line_mup_PT.Draw()

leg.AddEntry(line_mup_PT, "Selection cut", "l")

c_mup_PT.SaveAs("mup_PT.pdf")
c_mup_PT.Close()


# mum_PT
f_mum_PT_data = ROOT.TFile.Open("PbPb2025_upsilon_all_small.root")
tree_mum_PT_data = f_mum_PT_data.Get("tree")

f_mum_PT_MC = ROOT.TFile.Open("PbPb2025_upsilon1s_veloopen_MC_small.root")
tree_mum_PT_MC = f_mum_PT_MC.Get("tree")

c_mum_PT = ROOT.TCanvas("c_mum_PT", "mum_PT", 1000, 600)


tree_mum_PT_data.Draw("mum_PT>>h_mum_PT_data(100,0,15000)", "")
h_mum_PT_data = ROOT.gDirectory.Get("h_mum_PT_data") 

tree_mum_PT_MC.Draw("mum_PT>>h_mum_PT_mc(100,0,15000)", "")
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


leg = ROOT.TLegend(0.68, 0.75, 0.88, 0.88)
leg.SetBorderSize(0)
leg.SetTextSize(0.05)
leg.SetTextFont(132)
leg.AddEntry(h_mum_PT_data, "Data", "l") 
leg.AddEntry(h_mum_PT_mc, "MC", "l")
leg.Draw()


c_mum_PT.Update()

line_mum_PT = ROOT.TLine(1000, c_mum_PT.GetUymin(), 1000, c_mum_PT.GetUymax())
line_mum_PT.SetLineColor(ROOT.kBlack)
line_mum_PT.SetLineStyle(2)
line_mum_PT.SetLineWidth(2)
line_mum_PT.Draw()  

leg.AddEntry(line_mum_PT, "Selection cut", "l")

c_mum_PT.SaveAs("mum_PT.pdf")
c_mum_PT.Close()


# mup_PIDMU
f_mup_PIDMU_data = ROOT.TFile.Open("PbPb2025_upsilon_all_small.root")
tree_mup_PIDMU_data = f_mup_PIDMU_data.Get("tree")

f_mup_PIDMU_MC = ROOT.TFile.Open("PbPb2025_upsilon1s_veloopen_MC_small.root")
tree_mup_PIDMU_MC = f_mup_PIDMU_MC.Get("tree")

c_mup_PIDMU = ROOT.TCanvas("c_mup_PIDMU", "mup_PIDMU", 1000, 600)


tree_mup_PIDMU_data.Draw("mup_PIDMU>>h_mup_PIDMU_data(100, -0.5, 16)", "")
h_mup_PIDMU_data = ROOT.gDirectory.Get("h_mup_PIDMU_data") 

tree_mup_PIDMU_MC.Draw("mup_PIDMU>>h_mup_PIDMU_mc(100, -0.5, 16)", "")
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


leg = ROOT.TLegend(0.68, 0.75, 0.88, 0.88)
leg.SetBorderSize(0)
leg.SetTextSize(0.05)
leg.SetTextFont(132)
leg.AddEntry(h_mup_PIDMU_data, "Data", "l") 
leg.AddEntry(h_mup_PIDMU_mc, "MC", "l")
leg.Draw()


c_mup_PIDMU.Update()

line_mup_PIDMU = ROOT.TLine(0, c_mup_PIDMU.GetUymin(), 0, c_mup_PIDMU.GetUymax())
line_mup_PIDMU.SetLineColor(ROOT.kBlack)
line_mup_PIDMU.SetLineStyle(2)
line_mup_PIDMU.SetLineWidth(2)
line_mup_PIDMU.Draw()  

leg.AddEntry(line_mup_PIDMU, "Selection cut", "l")

c_mup_PIDMU.SaveAs("mup_PIDMU.pdf")
c_mup_PIDMU.Close()


# mum_PIDMU
f_mum_PIDMU_data = ROOT.TFile.Open("PbPb2025_upsilon_all_small.root")
tree_mum_PIDMU_data = f_mum_PIDMU_data.Get("tree")

f_mum_PIDMU_MC = ROOT.TFile.Open("PbPb2025_upsilon1s_veloopen_MC_small.root")
tree_mum_PIDMU_MC = f_mum_PIDMU_MC.Get("tree")

c_mum_PIDMU = ROOT.TCanvas("c_mum_PIDMU", "mum_PIDMU", 1000, 600)


tree_mum_PIDMU_data.Draw("mum_PIDMU>>h_mum_PIDMU_data(100, -0.5, 16)", "")
h_mum_PIDMU_data = ROOT.gDirectory.Get("h_mum_PIDMU_data") 

tree_mum_PIDMU_MC.Draw("mum_PIDMU>>h_mum_PIDMU_mc(100, -0.5, 16)", "")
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


leg = ROOT.TLegend(0.68, 0.75, 0.88, 0.88)
leg.SetBorderSize(0)
leg.SetTextSize(0.05)
leg.SetTextFont(132)
leg.AddEntry(h_mum_PIDMU_data, "Data", "l") 
leg.AddEntry(h_mum_PIDMU_mc, "MC", "l")
leg.Draw()


c_mum_PIDMU.Update()

line_mum_PIDMU = ROOT.TLine(0, c_mum_PIDMU.GetUymin(), 0, c_mum_PIDMU.GetUymax())
line_mum_PIDMU.SetLineColor(ROOT.kBlack)                                           
line_mum_PIDMU.SetLineStyle(2)                                                     
line_mum_PIDMU.SetLineWidth(2)                                                     
line_mum_PIDMU.Draw() 

leg.AddEntry(line_mum_PIDMU, "Selection cut", "l")

c_mum_PIDMU.SaveAs("mum_PIDMU.pdf")
c_mum_PIDMU.Close()

# mup_PROBNNMU
f_mup_PROBNNMU_data = ROOT.TFile.Open("PbPb2025_upsilon_all_small.root")
tree_mup_PROBNNMU_data = f_mup_PROBNNMU_data.Get("tree")

f_mup_PROBNNMU_MC = ROOT.TFile.Open("PbPb2025_upsilon1s_veloopen_MC_small.root")
tree_mup_PROBNNMU_MC = f_mup_PROBNNMU_MC.Get("tree")

c_mup_PROBNNMU = ROOT.TCanvas("c_mup_PROBNNMU", "mup_PROBNNMU", 1000, 600)


tree_mup_PROBNNMU_data.Draw("mup_PROBNNMU>>h_mup_PROBNNMU_data(50,0.8,1)", "")
h_mup_PROBNNMU_data = ROOT.gDirectory.Get("h_mup_PROBNNMU_data") 

tree_mup_PROBNNMU_MC.Draw("mup_PROBNNMU>>h_mup_PROBNNMU_mc(50,0.8,1)", "")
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


leg = ROOT.TLegend(0.60, 0.75, 0.88, 0.88)
leg.SetBorderSize(0)
leg.SetTextSize(0.05)
leg.SetTextFont(132)
leg.AddEntry(h_mup_PROBNNMU_data, "Data", "l") 
leg.AddEntry(h_mup_PROBNNMU_mc, "MC", "l")
leg.Draw()

c_mup_PROBNNMU.SetLogy()

c_mup_PROBNNMU.Update()

line_mup_PROBNNMU = ROOT.TLine(0.99, 10**c_mup_PROBNNMU.GetUymin(), 0.99, 10**c_mup_PROBNNMU.GetUymax())
line_mup_PROBNNMU.SetLineColor(ROOT.kBlack)
line_mup_PROBNNMU.SetLineStyle(2)
line_mup_PROBNNMU.SetLineWidth(2)
line_mup_PROBNNMU.Draw()  

leg.AddEntry(line_mup_PROBNNMU, "Selection cut", "l")

c_mup_PROBNNMU.SaveAs("mup_PROBNNMU.pdf")
c_mup_PROBNNMU.Close()


# mum_PROBNNMU
f_mum_PROBNNMU_data = ROOT.TFile.Open("PbPb2025_upsilon_all_small.root")
tree_mum_PROBNNMU_data = f_mum_PROBNNMU_data.Get("tree")

f_mum_PROBNNMU_MC = ROOT.TFile.Open("PbPb2025_upsilon1s_veloopen_MC_small.root")
tree_mum_PROBNNMU_MC = f_mum_PROBNNMU_MC.Get("tree")

c_mum_PROBNNMU = ROOT.TCanvas("c_mum_PROBNNMU", "mum_PROBNNMU", 1000, 600)


tree_mum_PROBNNMU_data.Draw("mum_PROBNNMU>>h_mum_PROBNNMU_data(50,0.8,1)", "")
h_mum_PROBNNMU_data = ROOT.gDirectory.Get("h_mum_PROBNNMU_data") 

tree_mum_PROBNNMU_MC.Draw("mum_PROBNNMU>>h_mum_PROBNNMU_mc(50,0.8,1)", "")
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


leg = ROOT.TLegend(0.60, 0.75, 0.88, 0.88)
leg.SetBorderSize(0)
leg.SetTextSize(0.05)
leg.SetTextFont(132)
leg.AddEntry(h_mum_PROBNNMU_data, "Data", "l") 
leg.AddEntry(h_mum_PROBNNMU_mc, "MC", "l")
leg.Draw()

c_mum_PROBNNMU.SetLogy()

c_mum_PROBNNMU.Update()

line_mum_PROBNNMU = ROOT.TLine(0.99, 10**c_mum_PROBNNMU.GetUymin(), 0.99, 10**c_mum_PROBNNMU.GetUymax())
line_mum_PROBNNMU.SetLineColor(ROOT.kBlack)
line_mum_PROBNNMU.SetLineStyle(2)
line_mum_PROBNNMU.SetLineWidth(2)
line_mum_PROBNNMU.Draw() 

leg.AddEntry(line_mum_PROBNNMU, "Selection cut", "l")

c_mum_PROBNNMU.SaveAs("mum_PROBNNMU.pdf")
c_mum_PROBNNMU.Close()

input()