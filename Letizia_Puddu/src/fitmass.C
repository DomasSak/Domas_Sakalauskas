#include "RooStats/SPlot.h"
#include <thread>
using namespace RooFit;

void fitmass(){
  gROOT->ProcessLine(".x src/lhcbstyle.C");
  TFile *f = TFile::Open("data/PbPb2025_upsilon_all_small.root");  //ntuple path
  TTree *oldtree = (TTree*)f->Get("tree");
  gROOT->cd();  // Keep the filtered tree in memory.
  TTree *tree = (TTree *)oldtree->CopyTree(Form("mum_PIDMU>3&&mup_PIDMU>3&&mum_PT>900&&mup_PT>900 && Ups_PT>300")); //to be modified!

  Long64_t N = tree->GetEntries();

  Double_t MM = 10000;
  Double_t WM = 1500;
  Double_t DM1 = 80;
  Double_t DM2 = 100;
  Double_t DM3 = 120;

  Double_t mean1 = 9460.;
  Double_t mean2 = 10023.;
  Double_t mean3 = 10355.;

  RooRealVar x("Ups_MASS","Ups_MASS",8000.,12000.,"[MeV/c^{2}]");
  RooDataSet data("mass","Ups_MASS",RooArgSet(x),Import(*tree));

  // Fit model for opposite-sign muon pairs
  RooRealVar d1("d1","d1",mean2-mean1);
  RooRealVar d2("d2","d2",mean3-mean1);

  RooRealVar mu1("mu1","mu1",mean1,mean1-DM1,mean1+DM1,"MeV/c^{2}");
  RooFormulaVar mu2("mu2","mu2","mu1+d1",RooArgList(mu1,d1));
  RooFormulaVar mu3("mu3","mu3","mu1+d2",RooArgList(mu1,d2));

  RooRealVar width1("width1","width1",54., 50., 70.);
  RooRealVar width12("width12","width12", 54., 50., 70.);

  RooFormulaVar width2("width2","width2", "width1*(10023./9460)", RooArgSet(width1));
  RooFormulaVar width22("width22","width22","width12*(10023./9460)", RooArgSet(width12));

  RooFormulaVar width3("width3","width3", "width1*(10355./9460)", RooArgSet(width1));
  RooFormulaVar width32("width32","width32","width12*(10355./9460)", RooArgSet(width12) );

  RooRealVar a1("a1","",2.);
  RooRealVar a2("a2","",2.);
  RooRealVar a3("a3","",2.);

  RooRealVar n1("n1","",1.);
  RooRealVar n2("n2","",1.);
  RooRealVar n3("n3","",1.);

  RooRealVar fCBU("fCBU","fCBU",0.5, 0.1, 1.);

  RooCBShape myCB1("CBMass1", "CBMass1", x, mu1, width1, a1, n1);
  RooGaussian mygaus1("GausMass1","GausMass1",x,mu1,width12);
  RooCBShape myCB2("CBMass2", "CBMass2", x, mu2, width2, a2, n2);
  RooGaussian mygaus2("GausMass2","GausMass2",x,mu2,width22);
  RooCBShape myCB3("CBMass3", "CBMass3", x, mu3, width3, a3, n3);
  RooGaussian mygaus3("GausMass3","GausMass3",x,mu3,width32);

  RooAddPdf sig_conv1("sig_conv1","sig_conv1",RooArgList(myCB1,mygaus1),fCBU);
  RooAddPdf sig_conv2("sig_conv2","sig_conv2",RooArgList(myCB2,mygaus2),fCBU);
  RooAddPdf sig_conv3("sig_conv3","sig_conv3",RooArgList(myCB3,mygaus3),fCBU);

  RooRealVar Nsignal1("Nsignal1","Nsignal1",N/2. , 0, N);
  RooRealVar Nsignal2("Nsignal2","Nsignal2",0.1*N, 0, N);
  RooRealVar Nsignal3("Nsignal3","Nsignal3",0.1*N, 0, N);

  RooExtendPdf sign1("sign1","sign1",sig_conv1,Nsignal1);
  RooExtendPdf sign2("sign2","sign2",sig_conv2,Nsignal2);
  RooExtendPdf sign3("sign3","sign3",sig_conv3,Nsignal3);

  RooRealVar p("p","p",-0.,-1.,1.);
  RooExponential bkg("bkg", "bkg", x, p);

  RooRealVar Nbkg("Nbkg", "yield of background", N * 0.5, 0., N);
  RooExtendPdf bkgn("bkgn","bkgn",bkg,Nbkg);

  RooAddPdf model("model", "signal and background", RooArgSet(sign1,sign2,sign3, bkgn));

  int nCpu = std::max(1, static_cast<int>(std::thread::hardware_concurrency()));

  model.fitTo(data,
            RooFit::Strategy(1),
            RooFit::NumCPU(nCpu),
            RooFit::Save(false));

  TCanvas *can = new TCanvas("can","",1700,1300);
  RooPlot* plot_frame = x.frame(Bins(40));
  data.plotOn (plot_frame, Name("data"), MarkerSize(2));
  model.plotOn(plot_frame, Name("sign1"), Components("sign1"), LineColor(kRed), LineStyle(kDashed), LineStyle(5));
  model.plotOn(plot_frame, Name("sign2"), Components("sign2"), LineColor(kGreen+2), LineStyle(kDashed), LineStyle(5));
  model.plotOn(plot_frame, Name("sign3"), Components("sign3"), LineColor(kOrange), LineStyle(kDashed), LineStyle(5));
  model.plotOn(plot_frame, Name("bkgn"), Components("bkgn"), LineColor(kViolet), LineStyle(7));
  model.plotOn(plot_frame, Name("model"), LineColor(kBlue), LineStyle(1));

  plot_frame->SetTitle("");
  plot_frame->SetLabelOffset(0.005, "Y");
  plot_frame->SetLabelSize(0.05, "XY");
  plot_frame->GetXaxis()->SetTitleSize(0.05);
  plot_frame->GetYaxis()->SetTitleSize(0.05);
  plot_frame->SetTitleOffset(1, "Y");
  plot_frame->SetXTitle("#it{m}(#mu^{#plus}#mu^{#minus}) [MeV/#it{c}^{2}]");
  plot_frame->Draw();

  RooArgSet params = RooArgList(a1, n1, a2, n2, a3, n3, width1, width2, width3, width12, width22, width32);

  double nbkg = Nbkg.getVal();
  double ups1 = Nsignal1.getVal();
  double ups2 = Nsignal2.getVal();
  double ups3 = Nsignal3.getVal();

  double ups1_err = Nsignal1.getError();
  double ups2_err = Nsignal2.getError();
  double ups3_err = Nsignal3.getError();

  double m1 = mu1.getVal();
  double w1 = width1.getVal();

  double m1_err = mu1.getError();
  double w1_err = width1.getError();

  double w12_err = width12.getError();
  double w12= width12.getVal();


  TLatex* txt11 = new TLatex(0.6, 0.65, Form("#mu(1S)= %.0f #pm %.0f [MeV/#it{c}^{2}]", m1, m1_err));
  txt11->SetTextFont(132);
  txt11->SetNDC();
  txt11->SetTextSize(0.05);
  plot_frame->addObject(txt11);

  TLatex* txt111 = new TLatex(0.6, 0.6, Form("#sigma_{CB}(1S)= %.0f #pm %.0f [MeV/#it{c}^{2}]", w1, w1_err));
  txt111->SetTextFont(132);
  txt111->SetNDC();
  txt111->SetTextSize(0.05);
  plot_frame->addObject(txt111);

  TLatex* txt1111 = new TLatex(0.6, 0.55, Form("#sigma_{G}(1S)= %.0f #pm %.0f [MeV/#it{c}^{2}]", w12, w12_err));
  txt1111->SetTextFont(132);
  txt1111->SetNDC();
  txt1111->SetTextSize(0.05);
  plot_frame->addObject(txt1111);

  TLatex* txt1 = new TLatex(0.6, 0.5, Form("N_{signal}(1S) = %.0f #pm %.0f", ups1, ups1_err));
  txt1->SetTextFont(132);
  txt1->SetLineColor(2);
  txt1->SetNDC();
  txt1->SetTextSize(0.05);
  plot_frame->addObject(txt1);

  TLatex* txt2 = new TLatex(0.6, 0.45, Form("N_{signal}(2S) = %.0f #pm %.0f", ups2, ups2_err));
  txt2->SetTextFont(132);
  txt2->SetLineColor(2);
  txt2->SetNDC();
  txt2->SetTextSize(0.05);
  plot_frame->addObject(txt2);

  TLatex* txt3 = new TLatex(0.6, 0.4, Form("N_{signal}(3S) = %.0f #pm %.0f", ups3, ups3_err));
  txt3->SetTextFont(132);
  txt3->SetLineColor(2);
  txt3->SetNDC();
  txt3->SetTextSize(0.05);
  plot_frame->addObject(txt3);

  TLatex* txt4 = new TLatex(0.6, 0.85, "LHCb Unofficial");
  txt4->SetTextFont(132);
  txt4->SetLineColor(2);
  txt4->SetNDC();
  txt4->SetTextSize(0.05);
  plot_frame->addObject(txt4);

  TLatex* txt5 = new TLatex(0.6, 0.80, "#sqrt{#it{s}_{NN}} = 5.36 TeV PbPb 2025");
  txt5->SetTextFont(132);
  txt5->SetLineColor(2);
  txt5->SetNDC();
  txt5->SetTextSize(0.05);
  plot_frame->addObject(txt5);

  TLatex* txt6 = new TLatex(0.18, 0.9, "nFTClusters<30000");
  txt6->SetTextFont(132);
  txt6->SetNDC();
  txt6->SetTextSize(0.04);
  plot_frame->addObject(txt6);


  // Vertical lines at the Upsilon(2S) and Upsilon(3S) masses

  /* TLine *line2S = new TLine(10023.4, 0, 10023.4, plot_frame->GetMaximum());
  line2S->SetLineColor(kPink);
  line2S->SetLineStyle(2);
  line2S->SetLineWidth(2);

  TLine *line3S = new TLine(10355.1, 0, 10355.1, plot_frame->GetMaximum());
  line3S->SetLineColor(kGreen);
  line3S->SetLineStyle(2);
  line3S->SetLineWidth(2);*/


  // Legend

  TLegend* leg = new TLegend(0.18, 0.18, 0.3, 0.4);
  leg->SetBorderSize(0);
  leg->SetTextSize(0.05);
  leg->SetTextFont(132);
  leg->SetLineColor(1);
  leg->SetLineStyle(1);
  leg->SetLineWidth(1);
  leg->SetFillColor(0);
  leg->SetFillStyle(1001);

  TLegendEntry *entry = leg->AddEntry("data", "Data", "lp");
  entry = leg->AddEntry("sign1", "#it{#Upsilon}(1S) signal", "l");
  entry = leg->AddEntry("sign2", "#it{#Upsilon}(2S) signal", "l");
  entry = leg->AddEntry("sign3", "#it{#Upsilon}(3S) signal", "l");
  entry = leg->AddEntry("bkgn", "Background", "l");
  entry = leg->AddEntry("model", "Total", "l");
  //entry = leg->AddEntry(line2S, "#it{#Upsilon}(2S) mass", "l");
  //entry = leg->AddEntry(line3S, "#it{#Upsilon}(3S) mass", "l");

  leg->Draw();
  plot_frame->addObject(leg);


  // Pull

  RooHist* hpull = plot_frame->pullHist("data", "model");
  hpull->SetMarkerStyle(20);
  hpull->SetLineWidth(0);
  hpull->GetXaxis()->SetLabelSize(0);
  hpull->GetYaxis()->SetLabelSize(0.15);
  hpull->GetXaxis()->SetRangeUser(8000,12000);
  hpull->SetMinimum(-3.5);
  hpull->SetMaximum(3.5);
  hpull->GetYaxis()->SetNdivisions(5, 0, 0);
  hpull->GetYaxis()->SetLabelOffset(0.01);
  hpull->GetYaxis()->SetLabelSize(0.3);
  hpull->GetYaxis()->SetTitleSize(0.3);
  hpull->GetYaxis()->SetTitleOffset(0.13);
  hpull->GetYaxis()->SetTitle("#Delta/#sigma");
  hpull->SetDrawOption("p");


  // Pull pad

  TPad *pad1 = new TPad("pad1", "pad1", 0., 0.85, 1., 0.98);
  pad1->SetTopMargin(0.1);
  pad1->SetBottomMargin(0.);
  pad1->Draw();
  pad1->cd();
  hpull->Draw();


  // Main Pad

  can->cd();

  TPad *pad2 = new TPad("pad2", "pad2", 0., 0., 1., 0.85);
  pad2->SetTopMargin(0.);
  pad2->SetBottomMargin(0.12);
  pad2->Draw();
  pad2->cd();

  plot_frame->Draw();

  // Draw the two lines ON TOP of the plot
  // line2S->Draw("same");
  // line3S->Draw("same");

  double r2 = ups2/ups1;
  double r3 = ups3/ups1;
  double err_r2= r2 * sqrt(pow(ups2_err / ups2, 2) + pow(ups1_err / ups1, 2));
  double err_r3= r3 * sqrt(pow(ups3_err / ups3, 2) + pow(ups1_err / ups1, 2));

  cout << " #it{#Upsilon}(1S) yield = " << ups1 << " +- " << ups1_err << endl;
  cout << " #it{#Upsilon}(2S) yield = " << ups2 << " +- " << ups2_err << endl;
  cout << " #it{#Upsilon}(3S) yield = " << ups3 << " +- " << ups3_err << endl;

  cout << "ratio N2/N1 = " << r2 << "+/-" << err_r2 << endl;
  cout << "ratio N3/N1 = " << r3 << "+/-" << err_r3 << endl;


  RooArgSet* floatPars = model.getParameters(data)->selectByAttrib("Constant", kFALSE);
  int nFitParam = floatPars->getSize();  // or ->size() depending on the ROOT version
  double chi2red = plot_frame->chiSquare("model", "data", nFitParam);

  cout << " chi2/ndf OS = " << chi2red << endl;

  ofstream out("results/nominal_results_cbg.txt");

  out << ups1 << " " << ups1_err << endl;
  out << ups2 << " " << ups2_err << endl;
  out << ups3 << " " << ups3_err << endl;
  out << r2 << " " << err_r2 << endl;
  out << r3 << " " << err_r3 << endl;
  out << chi2red << endl;

  out.close();

  can->SaveAs("results/fitmass_upscbg_all.pdf");
  can->Close();
}
