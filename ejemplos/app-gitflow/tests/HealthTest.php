<?php

namespace App\Tests;

use App\Health;
use PHPUnit\Framework\TestCase;

final class HealthTest extends TestCase
{
    public function testStatusIsOk(): void
    {
        self::assertSame('ok', (new Health())->status());
    }
}
