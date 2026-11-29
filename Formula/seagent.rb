class Seagent < Formula
  desc "Self-hosted AI agent with approval gates and sandboxed tools"
  homepage "https://github.com/Noob-2006/System-Engineering-Agent"
  version "0.2.2"
  license "Apache-2.0"

  on_macos do
    on_arm do
      url "https://github.com/Noob-2006/System-Engineering-Agent/releases/download/v0.2.2/seagent-aarch64-apple-darwin.tar.gz"
      sha256 "fa0a7a38fe3466f901eeb189824d5ed1d0be72d7e18a70ce1d0a6813439fdaf3"
    end
    on_intel do
      url "https://github.com/Noob-2006/System-Engineering-Agent/releases/download/v0.2.2/seagent-x86_64-apple-darwin.tar.gz"
      sha256 "44766f87a6cff0f2eaa076057c0aaca5055940cc52bd92f56471d4e58bf80ced"
    end
  end
  on_linux do
    on_arm do
      url "https://github.com/Noob-2006/System-Engineering-Agent/releases/download/v0.2.2/seagent-aarch64-unknown-linux-gnu.tar.gz"
      sha256 "5557a40f3468c5dbe11f2aea90d18013a3f31857b129f229c3cc11496f94a068"
    end
    on_intel do
      url "https://github.com/Noob-2006/System-Engineering-Agent/releases/download/v0.2.2/seagent-x86_64-unknown-linux-gnu.tar.gz"
      sha256 "47b2c5589ae1dd4f1733d04d5ce65f1fcbfd403204ef4eeb38b8dab8d61a45bb"
    end
  end

  def install
    # bin/seagent finds its skills and catalogs through ../share/seagent.
    prefix.install "bin", "share"
  end

  test do
    assert_match version.to_s, shell_output("#{bin}/seagent --version")
  end
end
