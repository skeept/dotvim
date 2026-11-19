return {
  { "tpope/vim-fugitive", cmd = { "Git", "G", "Gread", "Gwrite", "Gdiffsplit", "GMove", "GDelete", "GBrowse" } },
  {
    "NeogitOrg/neogit",
    dependencies = { "nvim-lua/plenary.nvim" },
    cmd = "Neogit",
    keys = {
      { "<leader>gi", "<cmd>Neogit<cr>", desc = "Neogit" },
    },
    opts = {},
  },
}
