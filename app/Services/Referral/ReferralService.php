<?php

namespace App\Services\Referral;

use App\Models\Master;
use App\Models\Referral;
use App\Repositories\ReferralRepository;

class ReferralService
{
    public function __construct(private ReferralRepository $referrals)
    {
    }

    public function registerReferral(Master $referred, string $code): ?Referral
    {
        $referrer = $this->referrals->findReferrerByCode($code);

        if (empty($referrer) || $referrer->id === $referred->id) {
            return null;
        }

        return $this->referrals->firstOrCreateForReferred($referred, $referrer);
    }

    public function rewardAmount(int $paymentAmount): int
    {
        $percent = (int) config('referral.percent');

        return (int) round($paymentAmount * $percent);
    }

    /**
     * @return array<int, array<string, mixed>>
     */
    public function referredMasters(Master $referrer): array
    {
        $accrued = $this->referrals->accruedAmountsByReferral($referrer->id);

        return $this->referrals->referredMasters($referrer->id)
            ->map(fn (Referral $referral) => [
                'referralId' => $referral->id,
                'masterId' => $referral->referred_master_id,
                'name' => $referral->referredMaster?->name,
                'attachedAt' => $referral->created_at?->toIso8601String(),
                'isCounted' => $referral->status === Referral::STATUS_REWARDED,
                'accruedAmount' => $accrued[$referral->id] ?? 0,
            ])
            ->values()
            ->all();
    }

    /**
     * @return array{accruedTotal: int, pendingTotal: int, paidTotal: int, countedReferrals: int}
     */
    public function earningsSummary(Master $referrer): array
    {
        return [
            ...$this->referrals->earningsTotals($referrer->id),
            'countedReferrals' => $this->referrals->countRewardedReferrals($referrer->id),
        ];
    }
}
