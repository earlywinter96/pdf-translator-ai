"use client";

import Link from "next/link";
import ThemeSwitcher from "./ThemeSwitcher";
import Image from "next/image";
import { useState } from "react";
import { ArrowUpRight, Menu, X } from "lucide-react";

import { trackSiteInteraction } from "@/lib/analytics";

export default function Navbar() {
  const [isOpen, setIsOpen] = useState(false);

  return (
    <nav className="fixed top-0 left-0 right-0 z-50 bg-[#020617]/95 backdrop-blur-sm border-b border-gray-800">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex justify-between items-center h-16">
          {/* Logo */}
            <Link href="/" onClick={() => setIsOpen(false)} className="flex items-center space-x-2">
              <Image
                src="/lipitranslate-logo.png"
                alt="LipiTranslate.in logo"
                width={34}
                height={34}
                priority
                className="h-8 w-8 rounded-lg"
              />
              <span className="text-xl sm:text-2xl font-semibold text-white">
                Lipi<span className="text-cyan-500">Translate.in</span>
              </span>
            </Link>

          {/* Desktop Navigation */}
          <div className="hidden md:flex items-center ml-auto gap-4 lg:gap-8">
            <Link
              href="/convert"
              onClick={() => trackSiteInteraction("nav_translate")}
              className="text-gray-300 hover:text-white transition-colors"
            >
              Translate
            </Link>
            <Link
              href="/about"
              onClick={() => trackSiteInteraction("nav_about")}
              className="text-gray-300 hover:text-white transition-colors"
            >
              About
            </Link>
            <Link
              href="/contact"
              onClick={() => trackSiteInteraction("nav_contact")}
              className="text-gray-300 hover:text-white transition-colors"
            >
              Contact
            </Link>
            <Link
              href="/privacy"
              onClick={() => trackSiteInteraction("nav_privacy")}
              className="text-gray-300 hover:text-white transition-colors"
            >
              Privacy
            </Link>
            <Link
              href="/enterprise"
              className="flex items-center gap-1.5 text-cyan-300 transition-colors rounded-lg border border-cyan-400/40 px-4 py-2 hover:bg-cyan-400/10"
            >
              Enterprise <ArrowUpRight size={16} aria-hidden="true" />
            </Link>
          </div>

          <ThemeSwitcher />

          {/* Mobile Menu Button */}
          <button
            aria-label={isOpen ? "Close navigation" : "Open navigation"}
            aria-expanded={isOpen}
            onClick={() => setIsOpen(!isOpen)}
            className="md:hidden p-2 rounded-lg text-gray-300 hover:bg-gray-800"
          >
            {isOpen ? <X size={24} /> : <Menu size={24} />}
          </button>
        </div>
      </div>

      {/* Mobile Menu */}
      {isOpen && (
        <div className="md:hidden bg-[#020617] border-t border-gray-800">
          <div className="px-4 py-4 space-y-3">
            <Link
              href="/convert"
              className="block text-gray-300 hover:text-white transition-colors"
              onClick={() => { setIsOpen(false); trackSiteInteraction("nav_translate"); }}
            >
              Translate
            </Link>
            <Link
              href="/about"
              className="block text-gray-300 hover:text-white transition-colors"
              onClick={() => { setIsOpen(false); trackSiteInteraction("nav_about"); }}
            >
              About
            </Link>
            <Link
              href="/contact"
              className="block text-gray-300 hover:text-white transition-colors"
              onClick={() => { setIsOpen(false); trackSiteInteraction("nav_contact"); }}
            >
              Contact
            </Link>
            <Link
              href="/privacy"
              className="block text-gray-300 hover:text-white transition-colors"
              onClick={() => { setIsOpen(false); trackSiteInteraction("nav_privacy"); }}
            >
              Privacy
            </Link>
            <Link
              href="/enterprise"
              onClick={() => setIsOpen(false)}
              className="flex items-center gap-1.5 text-cyan-300 transition-colors py-1"
            >
              Enterprise <ArrowUpRight size={16} aria-hidden="true" />
            </Link>
          </div>
        </div>
      )}
    </nav>
  );
}
