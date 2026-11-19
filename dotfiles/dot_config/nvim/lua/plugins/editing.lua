return {
  {
    "cappyzawa/trim.nvim",
    opts = {},
  },
  {
    "gbprod/substitute.nvim",
    opts = {},
    keys = {
      {
        "gs",
        function()
          require("substitute").operator()
        end,
        mode = "n",
        desc = "Substitute with register (motion)",
      },
      {
        "gss",
        function()
          require("substitute").line()
        end,
        mode = "n",
        desc = "Substitute line with register",
      },
      {
        "gS",
        function()
          require("substitute").eol()
        end,
        mode = "n",
        desc = "Substitute to end of line with register",
      },
      {
        "gs",
        function()
          require("substitute").visual()
        end,
        mode = "x",
        desc = "Substitute selection with register",
      },
    },
  },
  {
    "https://git.sr.ht/~swaits/scratch.nvim",
    lazy = true,
    keys = {
      { "<leader>bs", "<cmd>Scratch<cr>", desc = "Scratch Buffer", mode = "n" },
      { "<leader>bS", "<cmd>ScratchSplit<cr>", desc = "Scratch Buffer (split)", mode = "n" },
    },
    cmd = {
      "Scratch",
      "ScratchSplit",
    },
    opts = {},
  },
  { "chrisbra/NrrwRgn", cmd = { "NR", "NW", "NRV", "NRPrepare", "NRMulti" } },
  {
    "shougo/junkfile.vim",
    cmd = { "JunkfileOpen", "JunkFileBrowse", "JunkFileGrep" },
    keys = {
      { "<leader>j", group = "Junkfile", desc = "+Junkfile" },
      { "<leader>jf", "<cmd>JunkfileOpen<CR>", mode = { "n", "v" }, desc = "Open junkfile" },
      { "<leader>jb", "<cmd>JunkFileBrowse<CR>", mode = { "n", "v" }, desc = "Browse junkfiles" },
      { "<leader>jg", "<cmd>JunkFileGrep<CR>", mode = { "n", "v" }, desc = "Grep Junkfiles" },
    },
    dependencies = { "ibhagwan/fzf-lua" },
    config = function()
      local junkdir = vim.fn.expand("~/.cache/junkfile")
      if vim.fn.isdirectory(junkdir) == 0 then
        vim.fn.mkdir(junkdir, "p")
      end

      vim.api.nvim_create_user_command("JunkfileOpen", function(opts)
        local timestamp = os.date("%Y-%m-%d-%H%M%S.")
        vim.fn["junkfile#open"](timestamp, opts.args)
      end, {
        range = true,
        nargs = "?",
        desc = "Open a new junkfile with a timestamp",
      })

      vim.api.nvim_create_user_command("JunkFileBrowse", function()
        require("fzf-lua").files({
          prompt = "Junkfiles> ",
          cwd = junkdir,
        })
      end, {
        desc = "Browse junkfiles with fzf-lua",
      })

      vim.api.nvim_create_user_command("JunkFileGrep", function()
        require("fzf-lua").live_grep({
          prompt = "Junkfile grep> ",
          cwd = junkdir,
        })
      end, { desc = "Search inside junkfiles with fzf lua" })
    end,
  },
}
