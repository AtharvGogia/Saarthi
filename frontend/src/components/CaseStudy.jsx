import React from 'react'
import { motion } from 'framer-motion'
import { MessageSquare, Target, CheckCircle2 } from 'lucide-react'

export default function CaseStudy() {
  return (
    <div className="py-8 sm:py-12 px-4 sm:px-6 bg-gradient-to-b from-muted/30 to-muted/10 min-h-full">
      <div className="max-w-5xl mx-auto">
        <div className="grid md:grid-cols-2 gap-8 sm:gap-10 items-center">
          {/* Chat conversation demo */}
          <motion.div
            className="space-y-4 sm:space-y-5"
            initial={{ opacity: 0, x: -24 }}
            whileInView={{ opacity: 1, x: 0 }}
            viewport={{ once: true }}
            transition={{ type: 'spring', stiffness: 120, damping: 20 }}
          >
            <div className="flex flex-col gap-1.5">
              <span className="text-[10px] font-bold uppercase tracking-wider text-muted-foreground ml-3">User</span>
              <div className="bg-white border border-border/60 shadow-sm p-3.5 sm:p-4 rounded-2xl rounded-tl-none max-w-[88%]">
                <p className="text-sm font-medium">&ldquo;Am I eligible for PM Kisan?&rdquo;</p>
              </div>
            </div>

            <div className="flex flex-col gap-1.5 items-end">
              <span className="text-[10px] font-bold uppercase tracking-wider text-[#185FA5] mr-3">Saarthi</span>
              <div className="bg-gradient-to-br from-[#1a1a2e] to-[#16213e] text-white p-4 sm:p-5 rounded-2xl rounded-tr-none max-w-[92%] shadow-lg">
                <p className="text-sm font-medium mb-2.5 font-mono leading-tight">Please answer:</p>
                <ul className="space-y-1 text-sm opacity-90">
                  <li>• Land size?</li>
                  <li>• Which state?</li>
                  <li>• Land ownership?</li>
                  <li>• Annual income?</li>
                </ul>
              </div>
            </div>

            <div className="flex flex-col gap-1.5 items-end">
              <div className="bg-gradient-to-br from-[#1a1a2e] to-[#16213e] text-white p-4 sm:p-5 rounded-2xl rounded-tr-none max-w-[92%] shadow-lg border-t border-white/10">
                <p className="text-sm sm:text-base font-bold mb-3 flex items-center gap-2">
                  <CheckCircle2 className="h-4 w-4 text-emerald-400 flex-shrink-0" />
                  You are eligible
                </p>
                <p className="text-xs sm:text-sm font-bold mb-1.5">Steps to apply:</p>
                <ol className="space-y-1 text-xs sm:text-sm opacity-90 list-decimal pl-4">
                  <li>Visit CSC</li>
                  <li>Carry Aadhaar</li>
                  <li>Bank details</li>
                </ol>
              </div>
            </div>
          </motion.div>

          {/* Step-by-Step Eligibility Checks card */}
          <motion.div
            className="relative group p-1"
            initial={{ opacity: 0, x: 24 }}
            whileInView={{ opacity: 1, x: 0 }}
            viewport={{ once: true }}
            transition={{ type: 'spring', stiffness: 120, damping: 20, delay: 0.15 }}
          >
            <div className="absolute -inset-1 bg-gradient-to-r from-[#185FA5] to-[#FF9933] rounded-2xl blur opacity-10 group-hover:opacity-20 transition duration-1000" />
            <div className="relative bg-white/90 backdrop-blur-sm border border-border/60 rounded-2xl p-6 sm:p-8 shadow-xl overflow-hidden">
              <div className="absolute top-0 right-0 -mr-16 -mt-16 w-48 h-48 bg-[#185FA5]/5 rounded-full blur-3xl pointer-events-none" />
              <h4 className="font-bold text-base sm:text-lg mb-3 flex items-center gap-2">
                <span className="h-2 w-2 rounded-full bg-green-500 flex-shrink-0" />
                Step-by-Step Eligibility Checks
              </h4>
              <p className="text-xs sm:text-sm text-muted-foreground mb-5 leading-relaxed">
                Saarthi reads the official rules for each scheme and asks only for the details it needs — land, income, age or state — before telling you whether you qualify.
              </p>
              <ul className="space-y-2.5 text-xs sm:text-sm text-muted-foreground">
                <li className="flex items-start gap-2">
                  <span className="text-[#185FA5] font-bold">•</span>
                  <span>Answers based on official guidelines</span>
                </li>
                <li className="flex items-start gap-2">
                  <span className="text-[#185FA5] font-bold">•</span>
                  <span>Asks follow-up questions instead of guessing</span>
                </li>
                <li className="flex items-start gap-2">
                  <span className="text-[#185FA5] font-bold">•</span>
                  <span>Tells you the next steps to apply</span>
                </li>
              </ul>

              {/* Feature badges */}
              <div className="flex flex-wrap gap-2.5 mt-6 pt-5 border-t border-border/40">
                <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-blue-50 border border-blue-100 text-[#185FA5] text-xs font-medium">
                  <MessageSquare className="h-3 w-3" />
                  Chat
                </div>
                <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-emerald-50 border border-emerald-100 text-emerald-700 text-xs font-medium">
                  <Target className="h-3 w-3" />
                  Find My Schemes
                </div>
              </div>
            </div>
          </motion.div>
        </div>
      </div>
    </div>
  )
}
