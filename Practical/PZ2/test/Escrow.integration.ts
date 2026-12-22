import { expect } from "chai";
import { network } from "hardhat";

const { ethers, networkHelpers } = await network.create();

const AMOUNT = ethers.parseEther("100");
const REVIEW_PERIOD = 2 * 24 * 60 * 60;

async function deployFixture() {
  const [admin, customer, provider, arbiter] =
    await ethers.getSigners();

  const token = await ethers.deployContract(
    "PaymentToken", [admin.address]
  );

  await token.waitForDeployment();

  const registry = await ethers.deployContract(
    "ReputationRegistry", [admin.address]
  );

  await registry.waitForDeployment();

  const escrow = await ethers.deployContract(
    "ServiceEscrow",
    [
      await token.getAddress(),
      await registry.getAddress(),
      admin.address,
      arbiter.address,
      REVIEW_PERIOD,
    ]
  );

  await escrow.waitForDeployment();

  await (
    await registry.grantRole(
      await registry.ESCROW_ROLE(),
      await escrow.getAddress()
    )
  ).wait();

  await (await registry.connect(customer).register()).wait();
  await (await registry.connect(provider).register()).wait();

  await (
    await token.mint(customer.address, ethers.parseEther("1000"))
  ).wait();

  await (
    await token.connect(customer).approve(
      await escrow.getAddress(),
      ethers.MaxUint256
    )
  ).wait();

  async function createDeal() {
    const deadline = (await networkHelpers.time.latest()) + 3600;

    await (
      await escrow.connect(customer).createDeal(
        provider.address,
        AMOUNT,
        deadline,
        "Software development"
      )
    ).wait();

    return await escrow.dealCount();
  }

  return {
    admin, customer, provider, arbiter,
    token, registry, escrow, createDeal
  };
}

describe("Escrow integration", function () {
  it("Completes the full service payment workflow", async function () {
    const {
      customer, provider, token,
      registry, escrow, createDeal
    } = await networkHelpers.loadFixture(deployFixture);

    const id = await createDeal();

    expect(
      await token.balanceOf(await escrow.getAddress())
    ).to.equal(AMOUNT);

    await (await escrow.connect(provider).markDelivered(id)).wait();

    await expect(
      escrow.connect(customer).confirmCompletion(id)
    ).to.emit(escrow, "DealSettled")
      .withArgs(id, 3n, 0n, AMOUNT);

    expect(
      await escrow.pendingWithdrawals(provider.address)
    ).to.equal(AMOUNT);

    await expect(
      escrow.connect(provider).withdraw()
    ).to.emit(escrow, "Withdrawal")
      .withArgs(provider.address, AMOUNT);

    expect(
      await token.balanceOf(provider.address)
    ).to.equal(AMOUNT);

    expect(
      await token.balanceOf(await escrow.getAddress())
    ).to.equal(0n);

    expect(
      (await registry.getReputation(provider.address)).completedDeals
    ).to.equal(1n);
  });

  it("Returns the deposit after the deadline", async function () {
    const {
      customer, token, registry, escrow, createDeal
    } = await networkHelpers.loadFixture(deployFixture);

    const id = await createDeal();
    const deal = await escrow.getDeal(id);

    await networkHelpers.time.increaseTo(
      Number(deal.deadline)
    );

    await (await escrow.refundExpired(id)).wait();
    await (await escrow.connect(customer).withdraw()).wait();

    expect(
      await token.balanceOf(customer.address)
    ).to.equal(ethers.parseEther("1000"));

    expect(
      (await registry.getReputation(customer.address)).refundedDeals
    ).to.equal(1n);
  });

  it("Resolves a dispute and splits the deposit", async function () {
    const {
      customer, provider, arbiter,
      token, registry, escrow, createDeal
    } = await networkHelpers.loadFixture(deployFixture);

    const id = await createDeal();

    await (await escrow.connect(provider).markDelivered(id)).wait();
    await (await escrow.connect(customer).openDispute(id)).wait();
    await (await escrow.connect(arbiter).resolveDispute(id, 6000)).wait();

    await (await escrow.connect(provider).withdraw()).wait();
    await (await escrow.connect(customer).withdraw()).wait();

    expect(
      await token.balanceOf(provider.address)
    ).to.equal(ethers.parseEther("60"));

    expect(
      await token.balanceOf(customer.address)
    ).to.equal(ethers.parseEther("940"));

    expect(
      await token.balanceOf(await escrow.getAddress())
    ).to.equal(0n);

    expect(
      (await registry.getReputation(provider.address)).resolvedDeals
    ).to.equal(1n);
  });

  it("Completes an uncontested deal after review", async function () {
    const {
      provider, token, escrow, createDeal
    } = await networkHelpers.loadFixture(deployFixture);

    const id = await createDeal();

    await (await escrow.connect(provider).markDelivered(id)).wait();

    const deal = await escrow.getDeal(id);

    await networkHelpers.time.increaseTo(
      Number(deal.reviewDeadline)
    );

    await (await escrow.completeAfterReview(id)).wait();
    await (await escrow.connect(provider).withdraw()).wait();

    expect(
      await token.balanceOf(provider.address)
    ).to.equal(AMOUNT);
  });

  it("Accumulates withdrawals across multiple deals", async function () {
    const {
      customer, provider, token,
      registry, escrow, createDeal
    } = await networkHelpers.loadFixture(deployFixture);

    const first = await createDeal();
    const second = await createDeal();

    for (const id of [first, second]) {
      await (await escrow.connect(provider).markDelivered(id)).wait();
      await (await escrow.connect(customer).confirmCompletion(id)).wait();
    }

    expect(
      await escrow.pendingWithdrawals(provider.address)
    ).to.equal(AMOUNT * 2n);

    await (await escrow.connect(provider).withdraw()).wait();

    expect(
      await token.balanceOf(provider.address)
    ).to.equal(AMOUNT * 2n);

    expect(
      (await registry.getReputation(provider.address)).completedDeals
    ).to.equal(2n);
  });

  it("Rolls back settlement if registry authorization is missing", async function () {
    const {
      customer, provider, registry, escrow, createDeal
    } = await networkHelpers.loadFixture(deployFixture);

    const id = await createDeal();

    await (await escrow.connect(provider).markDelivered(id)).wait();

    await (
      await registry.revokeRole(
        await registry.ESCROW_ROLE(),
        await escrow.getAddress()
      )
    ).wait();

    await expect(
      escrow.connect(customer).confirmCompletion(id)
    ).to.be.revertedWithCustomError(
      registry, "AccessControlUnauthorizedAccount"
    );

    expect((await escrow.getDeal(id)).status).to.equal(1n);

    expect(
      await escrow.pendingWithdrawals(provider.address)
    ).to.equal(0n);
  });
});
