import { artifacts, network } from "hardhat";
import { mkdir, writeFile } from "node:fs/promises";

const { ethers } = await network.create();

const signers = await ethers.getSigners();
const admin = signers[0];

if (!admin) {
  throw new Error("Deployment account is missing");
}

const { chainId } = await ethers.provider.getNetwork();
const isLocal = chainId === 31337n;

const arbiter =
  process.env.ESCROW_ARBITER_ADDRESS ||
  (isLocal ? signers[3]?.address : admin.address);

if (!arbiter || !ethers.isAddress(arbiter)) {
  throw new Error("Invalid arbiter address");
}

const reviewPeriod = 172800;

const token = await ethers.deployContract(
  "PaymentToken",
  [admin.address]
);

await token.waitForDeployment();

const receipt = await token.deploymentTransaction()?.wait();

if (!receipt) {
  throw new Error("Missing deployment receipt");
}

const registry = await ethers.deployContract(
  "ReputationRegistry",
  [admin.address]
);

await registry.waitForDeployment();

const escrow = await ethers.deployContract(
  "ServiceEscrow",
  [
    await token.getAddress(),
    await registry.getAddress(),
    admin.address,
    arbiter,
    reviewPeriod,
  ]
);

await escrow.waitForDeployment();

await (
  await registry.grantRole(
    await registry.ESCROW_ROLE(),
    await escrow.getAddress()
  )
).wait();

if (isLocal && signers[1]) {
  await (
    await token.mint(
      signers[1].address,
      ethers.parseEther("1000")
    )
  ).wait();
}

const deployment = {
  chainId: Number(chainId),
  deploymentBlock: receipt.blockNumber,
  admin: admin.address,
  arbiter,
  reviewPeriod,
  token: await token.getAddress(),
  registry: await registry.getAddress(),
  escrow: await escrow.getAddress(),
  abis: {
    token: (await artifacts.readArtifact("PaymentToken")).abi,
    registry: (await artifacts.readArtifact("ReputationRegistry")).abi,
    escrow: (await artifacts.readArtifact("ServiceEscrow")).abi,
  },
};

await mkdir("dapp/deployments", { recursive: true });

await writeFile(
  `dapp/deployments/${chainId}.json`,
  JSON.stringify(deployment, null, 2)
);

const { abis, ...summary } = deployment;

console.log(JSON.stringify(summary, null, 2));
console.log("Deployment completed");

if (isLocal) {
  console.log("Customer:", signers[1]?.address);
  console.log("Provider:", signers[2]?.address);
}
