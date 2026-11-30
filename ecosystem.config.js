module.exports = {
  apps: [
    {
      name: "backend",
      cwd: "./backend",
      script: "python3",
      args: "app.py"
    },
    {
      name: "frontend",
      cwd: "./frontend",
      script: "npm",
      args: "run dev"
    }
  ]
}
